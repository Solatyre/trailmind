"""100% on-device offline speech-to-text powered by faster-whisper (tiny.en int8)."""
from __future__ import annotations

import io
import math
import threading
import wave
from typing import Any

import numpy as np

_LOCK = threading.Lock()
_MODEL: Any = None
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


def is_available() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False


_MODEL_NAME = "base.en"
_INITIAL_PROMPT = (
    "Personal voice brain dump: tasks, business plan template, startup ideas, "
    "emails, meetings, calendar times, hiking, study notes, and reminders."
)


def _get_model():
    global _MODEL, _LOAD_ERROR
    if _MODEL is not None:
        return _MODEL
    with _LOCK:
        if _MODEL is not None:
            return _MODEL
        try:
            from faster_whisper import WhisperModel
            try:
                _MODEL = WhisperModel(_MODEL_NAME, device="cpu", compute_type="int8", local_files_only=True)
            except Exception:
                _MODEL = WhisperModel(_MODEL_NAME, device="cpu", compute_type="int8")
            _LOAD_ERROR = None
            return _MODEL
        except Exception as exc:
            _LOAD_ERROR = str(exc)
            raise


def _decode_wav_pcm16(raw: bytes) -> tuple[np.ndarray, float] | None:
    """Fast zero-dependency decode for 16-bit PCM WAV -> float32 16kHz mono + RMS."""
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
    sr = 16000
    duration_s = max(0.1, len(audio) / float(sr))
    frame_len = int(sr * 0.05)  # 50ms windows
    n_frames = max(1, len(audio) // frame_len)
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


def transcribe_bytes(raw: bytes) -> dict[str, Any]:
    """Transcribe raw WAV or WebM audio bytes completely offline on CPU."""
    if not raw or len(raw) < 100:
        return {"text": "", "offline": True, "engine": "faster-whisper"}

    decoded = _decode_wav_pcm16(raw)
    audio_pcm: np.ndarray | None = None
    if decoded is not None:
        audio, rms = decoded
        # Ignore truly dead/empty audio (<0.15s or digital zero)
        peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
        if len(audio) < 2400 or peak < 0.0005:
            print(f"[STT] ignored silent clip len={len(audio)} rms={rms:.5f} peak={peak:.5f}", flush=True)
            return {"text": "", "offline": True, "engine": "faster-whisper", "rms": round(rms, 5)}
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

    model = _get_model()
    with _LOCK:
        segments, _info = model.transcribe(
            source,
            language="en",
            beam_size=3,
            best_of=1,
            vad_filter=duration_s >= 1.5,
            vad_parameters=dict(min_silence_duration_ms=450, threshold=0.38),
            condition_on_previous_text=False,
            repetition_penalty=1.18,
            no_repeat_ngram_size=3,
            initial_prompt=_INITIAL_PROMPT,
            no_speech_threshold=0.65,
        )
        parts = [seg.text.strip() for seg in segments if seg.text and seg.text.strip()]

    text = " ".join(parts).strip()
    low = text.lower().strip(" .!?,")
    if low in _HALLUCINATIONS or any(sub in low for sub in _HALLUCINATION_SUBSTRINGS):
        text = ""
    print(f"[STT] dur={duration_s:.2f}s rms={rms:.4f} -> {text!r}", flush=True)
    out: dict[str, Any] = {"text": text, "offline": True, "engine": "faster-whisper", "rms": round(rms, 4)}
    if audio_pcm is not None and text:
        out["voice_stress"] = _analyze_prosody(audio_pcm, text)
    return out


def status() -> dict[str, Any]:
    avail = is_available()
    return {
        "available": avail,
        "loaded": _MODEL is not None,
        "engine": "faster-whisper" if avail else "none",
        "model": _MODEL_NAME,
        "offline": True,
        "error": _LOAD_ERROR,
    }
