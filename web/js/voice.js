// On-device voice helpers: SpeechSynthesis + 100% local offline mic capture
// (getUserMedia -> 16kHz mono PCM WAV -> localhost /api/transcribe via faster-whisper)
// with graceful fallback to browser SpeechRecognition if local STT is unavailable.

const SR = typeof window !== 'undefined' ? (window.SpeechRecognition || window.webkitSpeechRecognition) : null;
const HAS_GUM = typeof navigator !== 'undefined' && !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);

let localSttAvailable = null; // null = unknown, true/false after /api/stt/status probe

export async function probeLocalStt() {
  if (localSttAvailable !== null) return localSttAvailable;
  try {
    const res = await fetch('/api/stt/status', { headers: { Accept: 'application/json' } });
    if (res.ok) {
      const data = await res.json();
      localSttAvailable = !!data.available;
      return localSttAvailable;
    }
  } catch { /* ignore */ }
  localSttAvailable = false;
  return false;
}

export function voiceSupport() {
  return {
    stt: HAS_GUM || !!SR,
    mic: HAS_GUM,
    browserStt: !!SR,
    tts: typeof window !== 'undefined' && 'speechSynthesis' in window && typeof window.SpeechSynthesisUtterance === 'function',
  };
}

let preferredVoice = null;

function pickWarmVoice() {
  if (!voiceSupport().tts) return null;
  const voices = window.speechSynthesis.getVoices() || [];
  if (!voices.length) return null;
  // Rank natural/neural UK & warm conversational voices ahead of robotic legacy SAPI voices
  const score = (v) => {
    const n = (v.name || '').toLowerCase();
    const l = (v.lang || '').toLowerCase();
    let s = 0;
    if (l.startsWith('en-gb')) s += 40;
    else if (l.startsWith('en')) s += 20;
    else return -100;
    if (/natural|neural|online/.test(n)) s += 100;
    if (/sonia|libby|maisie|ryan|aria|jenny|samantha|karen|serena|martha|daniel/.test(n)) s += 45;
    if (/google uk english/.test(n)) s += 60;
    if (/google us english/.test(n)) s += 35;
    if (/hazel|susan|george/.test(n)) s += 10;
    if (/david|zira|mark/.test(n)) s -= 10;
    return s;
  };
  const ranked = [...voices].sort((a, b) => score(b) - score(a));
  preferredVoice = ranked[0] || null;
  return preferredVoice;
}

if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
  window.speechSynthesis.onvoiceschanged = () => { preferredVoice = null; pickWarmVoice(); };
}

/** Speak text with the warmest natural voice available; resolves when finished. */
export function speak(text) {
  return new Promise((resolve) => {
    if (!voiceSupport().tts || !text) return resolve(false);
    try {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      const voice = preferredVoice || pickWarmVoice();
      if (voice) {
        u.voice = voice;
        u.lang = voice.lang || 'en-GB';
      } else {
        u.lang = document.documentElement.lang || 'en-GB';
      }
      u.rate = 0.98;
      u.pitch = 1.03;
      let done = false;
      const fin = (ok) => { if (!done) { done = true; resolve(ok); } };
      u.onend = () => fin(true);
      u.onerror = () => fin(false);
      setTimeout(() => fin(true), 4000 + text.length * 90);
      window.speechSynthesis.speak(u);
    } catch {
      resolve(false);
    }
  });
}

export function stopSpeaking() {
  try { if (voiceSupport().tts) window.speechSynthesis.cancel(); } catch { /* ignore */ }
}

/** Downsample Float32 PCM chunks to 16kHz mono 16-bit PCM WAV Blob. */
function encodeWav16k(chunks, inputRate) {
  let total = 0;
  for (const c of chunks) total += c.length;
  if (!total) return null;

  const merged = new Float32Array(total);
  let off = 0;
  for (const c of chunks) { merged.set(c, off); off += c.length; }

  const outRate = 16000;
  let samples;
  if (inputRate === outRate) {
    samples = merged;
  } else {
    const ratio = inputRate / outRate;
    const outLen = Math.max(1, Math.round(merged.length / ratio));
    samples = new Float32Array(outLen);
    for (let i = 0; i < outLen; i++) {
      const idx = i * ratio;
      const lo = Math.floor(idx);
      const hi = Math.min(merged.length - 1, lo + 1);
      const frac = idx - lo;
      samples[i] = merged[lo] * (1 - frac) + merged[hi] * frac;
    }
  }

  const dataLen = samples.length * 2;
  const buf = new ArrayBuffer(44 + dataLen);
  const v = new DataView(buf);
  const wStr = (pos, str) => { for (let i = 0; i < str.length; i++) v.setUint8(pos + i, str.charCodeAt(i)); };
  wStr(0, 'RIFF');
  v.setUint32(4, 36 + dataLen, true);
  wStr(8, 'WAVE');
  wStr(12, 'fmt ');
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true); // PCM
  v.setUint16(22, 1, true); // mono
  v.setUint32(24, outRate, true);
  v.setUint32(28, outRate * 2, true);
  v.setUint16(32, 2, true);
  v.setUint16(34, 16, true);
  wStr(36, 'data');
  v.setUint32(40, dataLen, true);

  let pos = 44;
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    v.setInt16(pos, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
    pos += 2;
  }
  return new Blob([buf], { type: 'audio/wav' });
}

async function transcribeWav(blob) {
  const res = await fetch('/api/transcribe', {
    method: 'POST',
    headers: { 'Content-Type': 'audio/wav', Accept: 'application/json' },
    body: blob,
  });
  if (!res.ok) {
    const err = new Error(`Transcription failed (${res.status})`);
    err.status = res.status;
    throw err;
  }
  const data = await res.json();
  return {
    text: (data && data.text ? String(data.text) : '').trim(),
    voice_stress: (data && data.voice_stress) || null,
  };
}

function createBrowserRecognizer({ continuous = false, onInterim, onFinal, onEnd, onError } = {}) {
  if (!SR) return null;
  const rec = new SR();
  rec.lang = document.documentElement.lang || navigator.language || 'en-GB';
  rec.interimResults = true;
  rec.continuous = continuous;
  rec.maxAlternatives = 1;
  let running = false;
  let paused = false;
  let lastInterim = '';
  rec.onresult = (ev) => {
    let interim = '';
    for (let i = ev.resultIndex; i < ev.results.length; i++) {
      const r = ev.results[i];
      if (r.isFinal) {
        lastInterim = '';
        if (!paused && onFinal) onFinal(r[0].transcript.trim());
      } else {
        interim += r[0].transcript;
      }
    }
    if (interim) {
      lastInterim = interim.trim();
      if (!paused && onInterim) onInterim(lastInterim);
    }
  };
  rec.onerror = (ev) => onError && onError(ev.error || 'error');
  rec.onend = () => {
    running = false;
    if (lastInterim && !paused && onFinal) {
      const leftover = lastInterim;
      lastInterim = '';
      onFinal(leftover);
    }
    if (onEnd) onEnd();
  };
  return {
    start() { if (running) return; try { rec.start(); running = true; } catch { /* ignore */ } },
    pause() { paused = true; },
    resume() { paused = false; },
    stop() {
      running = false;
      try { rec.stop(); } catch { try { rec.abort(); } catch { /* ignore */ } }
      return Promise.resolve();
    },
    get running() { return running; },
  };
}

/**
 * Create a 100% local on-device recognizer using getUserMedia + 16kHz PCM WAV + /api/transcribe.
 * Automatically falls back to browser SpeechRecognition if local Whisper isn't available.
 * stop() returns a Promise that flushes the final spoken audio chunk before resolving.
 */
export function createRecognizer({ continuous = false, onInterim, onFinal, onReplace, onEnd, onError, onLevels, onTone } = {}) {
  if (!HAS_GUM) {
    return createBrowserRecognizer({ continuous, onInterim, onFinal, onEnd, onError });
  }

  let running = false;
  let paused = false;
  let stream = null;
  let actx = null;
  let source = null;
  let processor = null;
  let analyser = null;
  let gainZero = null;
  let raf = 0;
  let fallbackRec = null;

  let chunks = [];
  let allChunks = []; // Full unchopped recording so final pass has 100% full-sentence context!
  let sampleRate = 48000;
  let hasVoiceInChunk = false;
  let chunkStartAt = 0;
  let lastVoiceAt = 0;
  let inflight = Promise.resolve();
  let autoStopping = false;

  const SILENCE_RMS = 0.0025;
  const PAUSE_FLUSH_MS = continuous ? 1750 : 1350;
  const MIN_VOICE_MS = 450;
  const MAX_BUFFERED_CHUNKS = 750; // ~60s full recording cap

  function queueFlush({ force = false, full = false } = {}) {
    const src = full ? allChunks : chunks;
    if (!src.length) return inflight;
    if (!force && !full && !hasVoiceInChunk) {
      chunks = [];
      chunkStartAt = performance.now();
      return inflight;
    }
    const batch = src.slice();
    const rate = sampleRate;
    if (!full) {
      chunks = [];
      hasVoiceInChunk = false;
      chunkStartAt = performance.now();
    } else {
      chunks = [];
      allChunks = [];
      hasVoiceInChunk = false;
    }

    const blob = encodeWav16k(batch, rate);
    if (!blob || blob.size < 3000) return inflight;

    inflight = inflight.then(async () => {
      if (onInterim) onInterim(full ? 'Refining full transcript locally…' : 'Transcribing locally…');
      try {
        const res = await transcribeWav(blob);
        if (full && onReplace) {
          if (res.text) onReplace(res.text, res.voice_stress);
        } else if (res.text && onFinal) {
          onFinal(res.text, res.voice_stress);
        } else if (running && !paused && onInterim) {
          onInterim('');
        }
      } catch (err) {
        if (err && (err.status === 503 || err.status === 404)) {
          localSttAvailable = false;
        }
        if (onError) onError('stt-error', err?.message || 'Local transcription error');
      }
    });
    return inflight;
  }

  function cleanupAudio() {
    cancelAnimationFrame(raf);
    raf = 0;
    if (onLevels) onLevels(null);
    if (processor) { try { processor.disconnect(); } catch { /* ignore */ } processor = null; }
    if (gainZero) { try { gainZero.disconnect(); } catch { /* ignore */ } gainZero = null; }
    if (analyser) { try { analyser.disconnect(); } catch { /* ignore */ } analyser = null; }
    if (source) { try { source.disconnect(); } catch { /* ignore */ } source = null; }
    if (stream) { stream.getTracks().forEach((t) => t.stop()); stream = null; }
    if (actx) { actx.close().catch(() => {}); actx = null; }
  }

  async function startLocal() {
    const ok = await probeLocalStt();
    if (!running) return;
    if (!ok) {
      if (SR) {
        fallbackRec = createBrowserRecognizer({ continuous, onInterim, onFinal, onEnd, onError });
        if (fallbackRec) fallbackRec.start();
        return;
      }
      running = false;
      if (onError) onError('stt-unavailable', 'Local speech-to-text engine is not ready.');
      if (onEnd) onEnd();
      return;
    }

    try {
      let audioConstraint = { echoCancellation: true, noiseSuppression: true, autoGainControl: true };
      try {
        const devs = await navigator.mediaDevices.enumerateDevices();
        const inputs = devs.filter((d) => d.kind === 'audioinput' && d.deviceId);
        const real = inputs.find((d) => d.label && !/virtual|oculus|steam|vb-audio|cable/i.test(d.label) && /mic|array|intel|realtek|usb|headset|built-in/i.test(d.label));
        if (real && real.deviceId && real.deviceId !== 'default') {
          audioConstraint.deviceId = { ideal: real.deviceId };
        }
      } catch { /* fallback to default */ }
      stream = await navigator.mediaDevices.getUserMedia({ audio: audioConstraint });
    } catch (err) {
      running = false;
      const name = (err && err.name) || '';
      const code = (name === 'NotAllowedError' || name === 'PermissionDeniedError')
        ? 'not-allowed'
        : (name === 'NotFoundError' || name === 'DevicesNotFoundError')
          ? 'audio-capture'
          : 'mic-error';
      if (onError) onError(code, err?.message || '');
      if (onEnd) onEnd();
      return;
    }

    if (!running) { cleanupAudio(); return; }

    const AC = window.AudioContext || window.webkitAudioContext;
    actx = new AC();
    if (actx.state === 'suspended') {
      try { await actx.resume(); } catch { /* ignore */ }
    }
    sampleRate = actx.sampleRate || 48000;
    source = actx.createMediaStreamSource(stream);
    analyser = actx.createAnalyser();
    analyser.fftSize = 64;
    analyser.smoothingTimeConstant = 0.65;
    processor = actx.createScriptProcessor(4096, 1, 1);
    gainZero = actx.createGain();
    gainZero.gain.value = 0;

    source.connect(analyser);
    source.connect(processor);
    processor.connect(gainZero);
    gainZero.connect(actx.destination);

    chunkStartAt = performance.now();
    lastVoiceAt = 0;
    chunks = [];
    allChunks = [];
    hasVoiceInChunk = false;

    processor.onaudioprocess = (ev) => {
      if (!running || paused) return;
      const input = ev.inputBuffer.getChannelData(0);
      let sum = 0;
      for (let i = 0; i < input.length; i++) sum += input[i] * input[i];
      const rms = Math.sqrt(sum / input.length);
      const now = performance.now();

      const copy = new Float32Array(input);
      chunks.push(copy);
      allChunks.push(copy);
      if (chunks.length > 260) chunks.shift();
      if (allChunks.length > MAX_BUFFERED_CHUNKS) allChunks.shift();

      if (rms >= SILENCE_RMS) {
        if (!hasVoiceInChunk) {
          hasVoiceInChunk = true;
          chunkStartAt = now;
          if (onInterim) onInterim('Hearing you…');
        }
        lastVoiceAt = now;
      }

      // Only flush live preview on genuine natural pauses — NEVER hard-chop mid-sentence!
      if (hasVoiceInChunk) {
        const spokeMs = now - chunkStartAt;
        const quietMs = now - lastVoiceAt;
        if (quietMs >= PAUSE_FLUSH_MS && spokeMs >= MIN_VOICE_MS) {
          if (!continuous && !autoStopping) {
            autoStopping = true;
            apiObj.stop();
          } else {
            queueFlush();
          }
        }
      }
    };

    const freq = new Uint8Array(analyser.frequencyBinCount);
    let wasSpeaking = false;
    let spokeStartedAt = 0;
    let lastCueAt = 0;
    const tickLevels = () => {
      if (!running || !analyser) return;
      if (!paused) {
        analyser.getByteFrequencyData(freq);
        const boost = (v) => Math.min(1, Math.pow(Math.max(0, v), 0.65));
        const b0 = (freq[1] + freq[2]) / 420;
        const b1 = (freq[3] + freq[4]) / 420;
        const b2 = (freq[5] + freq[6] + freq[7]) / 630;
        const b3 = (freq[8] + freq[9]) / 420;
        const b4 = (freq[10] + freq[12]) / 420;
        const bars = [boost(b0), boost(b1), boost(b2), boost(b3), boost(b4)];
        if (onLevels) onLevels(bars);

        // Live tonality reactions: head nods on phrase pauses, ear perks on bright/rising tone, empathy on intense tone
        if (onTone) {
          const energy = (b0 + b1 + b2 + b3 + b4) / 5;
          const brightness = (b3 + b4) / (b0 + b1 + 0.08);
          const now = performance.now();
          const speakingNow = energy > 0.14;
          if (speakingNow && !wasSpeaking) {
            wasSpeaking = true;
            spokeStartedAt = now;
          } else if (!speakingNow && wasSpeaking) {
            wasSpeaking = false;
            if (now - spokeStartedAt > 420 && now - lastCueAt > 950) {
              lastCueAt = now;
              onTone({ cue: 'nod', energy, pitch: brightness });
            }
          } else if (speakingNow && now - lastCueAt > 1400) {
            if (energy > 0.56) {
              lastCueAt = now;
              onTone({ cue: 'empathy', energy, pitch: brightness });
            } else if (brightness > 0.92 && energy > 0.22) {
              lastCueAt = now;
              onTone({ cue: 'perk', energy, pitch: brightness });
            }
          }
        }
      }
      raf = requestAnimationFrame(tickLevels);
    };
    tickLevels();
  }

  const apiObj = {
    start() {
      if (running) return;
      running = true;
      paused = false;
      autoStopping = false;
      startLocal();
    },
    pause() {
      paused = true;
      if (fallbackRec) fallbackRec.pause();
      if (onLevels) onLevels(null);
      if (hasVoiceInChunk) queueFlush({ force: true });
    },
    resume() {
      paused = false;
      if (fallbackRec) fallbackRec.resume();
    },
    async stop() {
      if (fallbackRec) {
        const f = fallbackRec;
        fallbackRec = null;
        running = false;
        await f.stop();
        return;
      }
      if (!running && !stream) return;
      running = false;
      cleanupAudio();
      // Full-pass transcription on the complete unchopped recording when onReplace is provided!
      if (onReplace && allChunks.length) {
        await queueFlush({ force: true, full: true });
      } else {
        await queueFlush({ force: true, full: false });
      }
      if (onEnd) onEnd();
    },
    get running() { return running; },
  };

  return apiObj;
}

/**
 * Feed levels (array of 0..1) to cb from the mic via AnalyserNode.
 * Falls back to a simulated waveform when the mic is unavailable.
 */
export async function startLevels(cb) {
  let stopped = false;
  let raf = 0;
  let stream = null;
  let actx = null;
  try {
    if (!HAS_GUM) throw new Error('no mic');
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const AC = window.AudioContext || window.webkitAudioContext;
    actx = new AC();
    const src = actx.createMediaStreamSource(stream);
    const an = actx.createAnalyser();
    an.fftSize = 64;
    src.connect(an);
    const buf = new Uint8Array(an.frequencyBinCount);
    const loop = () => {
      if (stopped) return;
      an.getByteFrequencyData(buf);
      cb(Array.from(buf, (v) => v / 255));
      raf = requestAnimationFrame(loop);
    };
    loop();
  } catch {
    cb(null);
  }
  return () => {
    stopped = true;
    cancelAnimationFrame(raf);
    if (stream) stream.getTracks().forEach((t) => t.stop());
    if (actx) actx.close().catch(() => {});
    cb(null);
  };
}
