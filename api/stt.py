"""100% on-device offline speech-to-text powered by faster-whisper (int8).

Two passes (SPEC v1.3): live clips use the base model; the final pass uses TRAILMIND_STT_FINAL_MODEL
(default small.en) when it is cached locally, else the base model. Context-aware prompt, hotwords and
deterministic post-correction come from api/stt_context.py.
Optional: numpy and faster_whisper are imported lazily; models are never downloaded at runtime."""
from __future__ import annotations

import io
import math
import os
import threading
import wave
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from . import stt_context

if TYPE_CHECKING:  # numpy is optional (STT extra); never imported at module load
    import numpy as np

_LOCK = threading.Lock()
_MODEL: Any = None  # base model (kept for backward compatibility)
_MODELS: Dict[str, Any] = {}
_CACHED: Dict[str, bool] = {}
_LOAD_ERROR: str | None = None

_HALLUCINATIONS = {
    "thank you", "thank you.", "thanks", "thanks.",
    "thanks for watching", "thanks for watching.",
    "thank you for watching", "thank you for watching.",
    "thank you very much", "thank you very much.",
    "thank you very much for your time",
    "see you in the next video", "i'll see you in the next video",
    "thank you for all of your support", "please, thank you for all of your support.",
    "you", "you.", "bye", "bye.", "goodbye", "goodbye.",
    "subtitle", "subtitles", "[blank_audio]", "(blank audio)", "silence",
}
_HALLUCINATION_SUBSTRINGS = (
    "see you in the next video",
    "thanks for watching",
    "thank you for watching",
    "subscribe to",
    "thank you for all of your support",
)


_DEFAULT_MODEL = "base.en"
_MODEL_NAME = os.environ.get("TRAILMIND_STT_MODEL", "").strip() or _DEFAULT_MODEL
_DEFAULT_FINAL_MODEL = "small.en"
_FINAL_MODEL_NAME = os.environ.get("TRAILMIND_STT_FINAL_MODEL", "").strip() or _DEFAULT_FINAL_MODEL
_INITIAL_PROMPT = stt_context.DOMAIN_LINE
_HOTWORD_COUNT = 12
_READY = False


def _missing_msg() -> str:
    return f"model {_MODEL_NAME} not cached; run pwsh ./run.ps1 -FetchModel"


def _check_ready() -> str | None:
    """Return None when numpy, faster_whisper and the cached model are all present locally, else an error."""
    global _READY
    if _READY:
        return None
    if not _libs_ok():
        return "faster-whisper is not installed; run pwsh ./run.ps1 -FetchModel"
    if not _is_cached(_MODEL_NAME):
        return _missing_msg()
    _READY = True
    return None


def _libs_ok() -> bool:
    try:
        import numpy  # noqa: F401
        import faster_whisper  # noqa: F401
    except Exception:
        return False
    return True


def _is_cached(name: str) -> bool:
    """True when the model is a local directory or already in the local HF cache (never downloads)."""
    if _CACHED.get(name):
        return True
    ok = os.path.isdir(name)
    if not ok:
        try:
            from faster_whisper.utils import download_model
            download_model(name, local_files_only=True)
            ok = True
        except Exception:
            ok = False
    if ok:
        _CACHED[name] = True
    return ok


def is_available() -> bool:
    return _check_ready() is None


def final_model_available() -> bool:
    return _libs_ok() and _is_cached(_FINAL_MODEL_NAME)


def _resolve_model_name(mode: str) -> str:
    if mode == "final" and _FINAL_MODEL_NAME != _MODEL_NAME and final_model_available():
        return _FINAL_MODEL_NAME
    return _MODEL_NAME


def _get_model(name: str | None = None):
    """Lazily load a model once (default: the base model); guarded by the lock."""
    global _MODEL, _LOAD_ERROR
    name = name or _MODEL_NAME
    if name in _MODELS:
        return _MODELS[name]
    with _LOCK:
        if name in _MODELS:
            return _MODELS[name]
        if name == _MODEL_NAME:
            err = _check_ready()
        else:
            err = None if (_libs_ok() and _is_cached(name)) else f"model {name} not cached"
        if err:
            if name == _MODEL_NAME:
                _LOAD_ERROR = err
            raise RuntimeError(err)
        try:
            from faster_whisper import WhisperModel
            model = WhisperModel(name, device="cpu", compute_type="int8", local_files_only=True)
        except Exception as exc:
            if name == _MODEL_NAME:
                _LOAD_ERROR = f"{_missing_msg()} ({exc})"
            raise
        _MODELS[name] = model
        if name == _MODEL_NAME:
            _MODEL = model
            _LOAD_ERROR = None
        return model


def _decode_wav_pcm16(raw: bytes) -> tuple[np.ndarray, float] | None:
    """Fast decode for 16-bit PCM WAV -> float32 16kHz mono + RMS."""
    import numpy as np
    if len(raw) < 44 or raw[:4] != b"RIFF":
        return None
    try:
        with wave.open(io.BytesIO(raw), "rb") as wf:
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            sr = wf.getframerate()
            frames = wf.readframes(wf.getnframes())
        if sw != 2 or not frames:
            return None
        pcm = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
        if ch > 1:
            pcm = pcm.reshape(-1, ch).mean(axis=1)
        if sr != 16000 and len(pcm) > 0:
            # Linear resample to 16kHz
            target_len = max(1, int(round(len(pcm) * 16000.0 / sr)))
            x_old = np.linspace(0.0, 1.0, len(pcm), endpoint=False)
            x_new = np.linspace(0.0, 1.0, target_len, endpoint=False)
            pcm = np.interp(x_new, x_old, pcm).astype(np.float32)
        rms = float(math.sqrt(float(np.mean(pcm * pcm)))) if len(pcm) else 0.0
        return pcm, rms
    except Exception:
        return None


def _analyze_prosody(audio: np.ndarray, text: str) -> dict[str, Any]:
    """Compute 100% on-device vocal prosody features (speech rate, energy spikes, voiced ratio)."""
    import numpy as np
    sr = 16000
    duration_s = max(0.1, len(audio) / float(sr))
    frame_len = int(sr * 0.05)  # 50ms windows
    if len(audio) < frame_len:
        return {"score": 0, "level": "calm", "wpm": 0, "voiced_ratio": 0.0, "signals": []}
    n_frames = len(audio) // frame_len
    frames = audio[: n_frames * frame_len].reshape(n_frames, frame_len)
    frame_rms = np.sqrt(np.mean(frames * frames, axis=1))
    voiced = frame_rms > 0.012
    voiced_ratio = float(np.mean(voiced))
    voiced_s = max(0.15, float(np.sum(voiced)) * 0.05)

    words = [w for w in text.split() if any(ch.isalnum() for ch in w)]
    wpm = int(round(len(words) / (voiced_s / 60.0))) if len(words) >= 3 else 0
    rms_mean = float(np.mean(frame_rms[voiced])) if np.any(voiced) else float(np.mean(frame_rms))
    rms_peak = float(np.max(frame_rms)) if len(frame_rms) else 0.0
    crest = (rms_peak / rms_mean) if rms_mean > 1e-4 else 1.0
    variability = float(np.std(frame_rms[voiced]) / rms_mean) if np.sum(voiced) >= 3 and rms_mean > 1e-4 else 0.0

    score = 0
    signals: list[str] = []
    if wpm >= 175:
        score += 40
        signals.append(f"fast pace ({wpm} wpm)")
    elif wpm >= 145:
        score += 22
        signals.append(f"brisk pace ({wpm} wpm)")
    if voiced_ratio >= 0.82 and duration_s >= 1.8:
        score += 22
        signals.append("few pauses")
    if rms_mean >= 0.085 or crest >= 3.2:
        score += 20
        signals.append("elevated vocal energy")
    if variability >= 0.55:
        score += 18
        signals.append("tense cadence")

    score = min(100, score)
    level = "rushed" if score >= 55 else ("elevated" if score >= 28 else "calm")
    return {
        "score": score,
        "level": level,
        "wpm": wpm,
        "voiced_ratio": round(voiced_ratio, 2),
        "signals": signals,
    }


_HOTWORDS_OK: Optional[bool] = None


def _supports_hotwords(model) -> bool:
    global _HOTWORDS_OK
    if _HOTWORDS_OK is None:
        try:
            import inspect
            _HOTWORDS_OK = "hotwords" in inspect.signature(model.transcribe).parameters
        except Exception:
            _HOTWORDS_OK = False
    return bool(_HOTWORDS_OK)


def _empty(mode: str, model_name: str, **extra: Any) -> dict[str, Any]:
    out: dict[str, Any] = {"text": "", "raw_text": "", "corrections": [], "model": model_name,
                           "mode": mode, "offline": True, "engine": "faster-whisper"}
    out.update(extra)
    return out


def transcribe_bytes(raw: bytes, mode: str = "final", context: str = "",
                     vocab: Optional[List[str]] = None) -> dict[str, Any]:
    """Transcribe raw WAV or WebM audio bytes completely offline on CPU."""
    mode = "live" if mode == "live" else "final"
    vocab = list(vocab or [])
    model_name = _resolve_model_name(mode) if is_available() else _MODEL_NAME
    if not raw or len(raw) < 100:
        return _empty(mode, model_name)

    import numpy as np

    decoded = _decode_wav_pcm16(raw)
    audio_pcm: np.ndarray | None = None
    if decoded is not None:
        audio, rms = decoded
        # Ignore truly dead/empty audio (<0.15s or digital zero)
        peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
        if len(audio) < 2400 or peak < 0.0005:
            print(f"[STT] ignored silent clip len={len(audio)} rms={rms:.5f} peak={peak:.5f}", flush=True)
            return _empty(mode, model_name, rms=round(rms, 5))
        # Auto-gain normalize quiet laptop mics so Whisper always hears clear speech
        if peak < 0.6:
            gain = min(25.0, 0.75 / max(peak, 1e-5))
            audio = np.clip(audio * gain, -1.0, 1.0).astype(np.float32)
        source: Any = audio
        audio_pcm = audio
        duration_s = len(audio) / 16000.0
    else:
        source = io.BytesIO(raw)
        rms = 1.0
        duration_s = 2.0

    try:
        model = _get_model(model_name)
    except Exception:
        if model_name == _MODEL_NAME:
            raise
        model_name = _MODEL_NAME  # final model failed to load: fall back to the base model
        model = _get_model(model_name)
    kwargs: dict[str, Any] = dict(
        language="en",
        beam_size=5 if mode == "final" else 3,
        best_of=1,
        vad_filter=False,
        condition_on_previous_text=(mode == "final" and duration_s >= 1.5),
        repetition_penalty=1.05,
        no_repeat_ngram_size=0,
        initial_prompt=stt_context.build_prompt(context, vocab),
        no_speech_threshold=0.65,
    )
    if vocab and _supports_hotwords(model):
        # Only pass proper names as hotwords so Whisper never forces generic task words
        hot = [w for w in vocab if w[:1].isupper() and w.lower() not in stt_context.COMMON_WORDS][:_HOTWORD_COUNT]
        if hot:
            kwargs["hotwords"] = " ".join(hot)
    with _LOCK:
        segments, _info = model.transcribe(source, **kwargs)
        parts = [seg.text.strip() for seg in segments if seg.text and seg.text.strip()]

    raw_text = " ".join(parts).strip()
    low = raw_text.lower().strip(" .!?,")
    if low in _HALLUCINATIONS or any(sub in low for sub in _HALLUCINATION_SUBSTRINGS):
        raw_text = ""
    text, corrections = stt_context.correct(raw_text, vocab, context) if raw_text else ("", [])
    print(f"[STT] {mode} {model_name} dur={duration_s:.2f}s rms={rms:.4f} -> {text!r}", flush=True)
    out: dict[str, Any] = {"text": text, "raw_text": raw_text, "corrections": corrections,
                           "model": model_name, "mode": mode, "offline": True,
                           "engine": "faster-whisper", "rms": round(rms, 4)}
    if audio_pcm is not None and text:
        out["voice_stress"] = _analyze_prosody(audio_pcm, text)
    return out


def status() -> dict[str, Any]:
    err = _check_ready()
    return {
        "available": err is None,
        "loaded": _MODEL is not None,
        "engine": "faster-whisper",
        "model": _MODEL_NAME,
        "final_model": _FINAL_MODEL_NAME,
        "final_model_available": final_model_available(),
        "offline": True,
        "error": err or _LOAD_ERROR,
    }
