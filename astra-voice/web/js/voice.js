// Voice I/O. Demo mode uses the browser Web Speech API (no key); Sarvam mode uses
// the server proxy (/api/tts, /api/stt) and falls back to the browser on any error.

const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
export const canRecognise = Boolean(SR);
export const canSpeak = "speechSynthesis" in window;

const NO_SPEECH_MS = 6000;    // nothing heard for this long -> "couldn't hear you"
const END_OF_SPEECH_MS = 1400; // pause after final words -> answer complete
const INTERIM_SETTLE_MS = 2500; // interim text unchanged this long -> take it
const MAX_ANSWER_MS = 20000;  // hard cap on one answer
const LOCALES = { en: "en-IN", hi: "hi-IN", kn: "kn-IN", ta: "ta-IN", te: "te-IN" };
const RATE = 0.95, SLOW_RATE = 0.72; // slower speech on request (accessibility)

export class Voice {
  constructor(provider = "demo") {
    this.provider = provider;
    this.callId = null;
    this.cancelled = false;     // listening cancelled (typed answer / hang up)
    this.skipped = false;       // current prompt skipped
    this.lastFallback = null;   // lang spoken romanised for lack of a native voice
    this.ttsBroken = false;     // browser has speechSynthesis but it never produces audio
    this.unsupportedLocales = new Set(); // recogniser locales the browser rejected
    this.onNotice = null;       // (message) => void, for user-visible fallbacks
    this.slow = false;          // customer asked Astra to speak slowly
    this._rec = null;
    this._audio = null;
    this._stream = null;
    this.voices = canSpeak ? window.speechSynthesis.getVoices() : [];
    if (canSpeak) {
      window.speechSynthesis.addEventListener?.("voiceschanged", () => {
        this.voices = window.speechSynthesis.getVoices();
      });
    }
  }

  // Voices load asynchronously in Chrome/Edge; wait briefly so we don't wrongly report "no Kannada voice".
  async voicesReady(timeoutMs = 2000) {
    if (!canSpeak) return [];
    const start = Date.now();
    while (!this.voices.length && Date.now() - start < timeoutMs) {
      await new Promise((r) => setTimeout(r, 100));
      this.voices = window.speechSynthesis.getVoices();
    }
    return this.voices;
  }

  hasNativeVoice(lang) {
    return Boolean(this._pick(lang, false));
  }

  _pick(lang, allowEnglish = true) {
    const vs = this.voices;
    const want = (LOCALES[lang] || "en-IN").toLowerCase();
    const norm = (v) => v.lang.replace("_", "-").toLowerCase();
    const rank = (v) => (/natural|online|google/i.test(v.name) ? 0 : 1);
    const exact = vs.filter((v) => norm(v) === want).sort((a, b) => rank(a) - rank(b));
    if (exact.length) return exact[0];
    const prefix = vs.filter((v) => norm(v).startsWith(lang + "-") || norm(v) === lang);
    if (prefix.length) return prefix[0];
    if (!allowEnglish) return null;
    return vs.find((v) => norm(v) === "en-in") || vs.find((v) => norm(v).startsWith("en")) || null;
  }

  stopSpeaking() {
    this.skipped = true;
    if (canSpeak) window.speechSynthesis.cancel();
    if (this._audio) { this._audio.pause(); this._audio.onended?.(); this._audio = null; }
  }

  async speak(say, lang) {
    this.lastFallback = null;
    this.skipped = false;
    if (this.provider === "sarvam") {
      try { return await this._speakSarvam(say.text, lang); } catch (e) {
        if (this.skipped) return;
        console.warn("Sarvam TTS failed, using browser voice", e);
      }
    }
    return this._speakBrowser(say, lang);
  }

  async _speakSarvam(text, lang) {
    const r = await fetch("/api/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Astra": "1" },
      body: JSON.stringify({ text, lang, call_id: this.callId, slow: this.slow }),
    });
    if (!r.ok) throw new Error(`TTS ${r.status}`);
    const { audio_base64, mime } = await r.json();
    if (this.skipped) return;
    await new Promise((resolve, reject) => {
      const a = new Audio(`data:${mime || "audio/wav"};base64,${audio_base64}`);
      this._audio = a;
      a.onended = resolve;
      a.onerror = reject;
      a.play().catch(reject);
    });
    this._audio = null;
  }

  get captionsOnly() {
    return !canSpeak || this.ttsBroken || !this.voices.length;
  }

  async _speakBrowser(say, lang) {
    await this.voicesReady();
    if (this.captionsOnly) {
      // No usable voice on this machine: show captions and give the reader a moment.
      return new Promise((r) => setTimeout(r, Math.min(6000, Math.max(1500, say.text.length * 40))));
    }
    let voice = this._pick(lang, false);
    let text = say.text;
    if (!voice && lang !== "en") {
      // No Kannada/Hindi voice installed: speak the romanised line with an Indian-English voice.
      voice = this._pick("en");
      text = say.roman || say.text;
      this.lastFallback = lang;
    }
    // Chrome stops long utterances (~15 s), so speak sentence by sentence.
    const chunks = (text.match(/[^.?!।]+[.?!।]*/g) || [text]).map((c) => c.trim()).filter(Boolean);
    window.speechSynthesis.cancel();
    for (const chunk of chunks) {
      if (this.skipped) break;
      await this._utter(chunk, voice, lang);
    }
  }

  _utter(text, voice, lang) {
    return new Promise((resolve) => {
      const u = new SpeechSynthesisUtterance(text);
      if (voice) { u.voice = voice; u.lang = voice.lang; } else { u.lang = LOCALES[lang] || "en-IN"; }
      u.rate = this.slow ? SLOW_RATE : RATE;
      // Chrome sometimes never fires onend. The guard is generous (slow Indic voices) and
      // cancels speech when it fires, so we never start listening while still talking.
      let started = false;
      const guard = setTimeout(() => { window.speechSynthesis.cancel(); resolve(); }, Math.max(8000, text.length * 200));
      // If speech never starts, this browser's TTS is broken: switch to captions-only for the call.
      const startGuard = setTimeout(() => {
        if (started) return;
        this.ttsBroken = true;
        this.onNotice?.("This browser's text-to-speech is not producing audio, so Astra's lines are shown as captions only. Microsoft Edge or Chrome on Windows/macOS have built-in voices.");
        clearTimeout(guard);
        window.speechSynthesis.cancel();
        resolve();
      }, 4000);
      u.onstart = () => { started = true; clearTimeout(startGuard); };
      u.onend = u.onerror = () => { clearTimeout(guard); clearTimeout(startGuard); resolve(); };
      window.speechSynthesis.speak(u);
    });
  }

  cancelListening() {
    this.cancelled = true;
    try { this._rec?.abort(); } catch {}
    this._stopRecorder?.();
  }

  // Resolves {text, confidence} | {silence: true} | {cancelled: true}.
  // Rejects with Error(code) only for problems the user must fix (mic blocked, no mic, no recogniser).
  async listen(lang, locale, onInterim) {
    this.cancelled = false;
    if (this.provider === "sarvam") {
      try { return await this._listenRecorded(lang, onInterim); } catch (e) {
        if (e.message === "not-allowed" || e.message === "audio-capture") throw e;
        console.warn("Sarvam STT failed, using browser recognition", e);
      }
    }
    if (this.unsupportedLocales.has(locale)) locale = "en-IN";
    for (let attempt = 0; ; attempt++) {
      try {
        return await this._listenBrowser(locale, onInterim);
      } catch (e) {
        const code = e.message;
        if (code === "language-not-supported" && locale !== "en-IN") {
          // English recognition still understands romanised Kannada/Hindi ("houdu", "haan").
          this.unsupportedLocales.add(locale);
          this.onNotice?.(`This browser cannot recognise ${locale}; listening in English instead (romanised answers like “houdu” / “haan” still work).`);
          locale = "en-IN";
          continue;
        }
        if (code === "network" && attempt < 1) continue; // transient; retry once
        throw e;
      }
    }
  }

  _listenBrowser(locale, onInterim) {
    if (!SR) return Promise.reject(new Error("unsupported"));
    return new Promise((resolve, reject) => {
      const started = Date.now();
      let finalText = "", interim = "", confidence = null, heard = false, done = false;
      let timer = null, hardCap = null;

      const best = () => `${finalText} ${interim}`.replace(/\s+/g, " ").trim();
      const finish = (result) => {
        if (done) return;
        done = true;
        clearTimeout(timer);
        clearTimeout(hardCap);
        try { this._rec?.abort(); } catch {}
        resolve(result);
      };
      const answer = () => (best() ? { text: best(), confidence: finalText && !interim ? confidence : null } : { silence: true });
      const arm = (ms) => { clearTimeout(timer); timer = setTimeout(() => finish(heard ? answer() : { silence: true }), ms); };

      const startOnce = () => {
        const rec = new SR();
        this._rec = rec;
        rec.lang = locale;
        rec.interimResults = true;
        rec.continuous = true;   // don't cut "12 June ... 1978" at the first pause
        rec.maxAlternatives = 1;
        rec.onresult = (e) => {
          heard = true;
          interim = "";
          for (let i = e.resultIndex; i < e.results.length; i++) {
            const r = e.results[i];
            if (r.isFinal) { finalText += " " + r[0].transcript; confidence = r[0].confidence; }
            else interim += r[0].transcript;
          }
          onInterim?.(best());
          arm(interim ? INTERIM_SETTLE_MS : END_OF_SPEECH_MS);
        };
        rec.onerror = (e) => {
          if (e.error === "no-speech" || e.error === "aborted") return; // onend / timers handle these
          if (done) return;
          done = true;
          clearTimeout(timer);
          clearTimeout(hardCap);
          reject(new Error(e.error)); // not-allowed, network, audio-capture, language-not-supported
        };
        rec.onend = () => {
          if (done) return;
          if (this.cancelled) return finish({ cancelled: true });
          if (heard && best()) return finish(answer());
          // Ended with nothing (browser quirk or short timeout): keep listening until our silence window ends.
          if (Date.now() - started < NO_SPEECH_MS) { try { startOnce(); } catch { finish({ silence: true }); } }
          else finish({ silence: true });
        };
        rec.start();
      };

      arm(NO_SPEECH_MS);
      hardCap = setTimeout(() => finish(heard ? answer() : { silence: true }), MAX_ANSWER_MS);
      try { startOnce(); } catch { reject(new Error("start-failed")); }
    });
  }

  async _getStream() {
    if (this._stream && this._stream.active) return this._stream;
    try {
      this._stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    } catch (e) {
      throw new Error(e && e.name === "NotFoundError" ? "audio-capture" : "not-allowed");
    }
    return this._stream;
  }

  async _listenRecorded(lang, onInterim) {
    const stream = await this._getStream();
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 1024;
    ctx.createMediaStreamSource(stream).connect(analyser);
    const buf = new Float32Array(analyser.fftSize);
    const rec = new MediaRecorder(stream);
    const parts = [];
    rec.ondataavailable = (e) => e.data.size && parts.push(e.data);

    const result = await new Promise((resolve) => {
      const started = performance.now();
      let spoke = false, lastVoice = 0, raf = 0;
      const stop = (silence) => {
        cancelAnimationFrame(raf);
        this._stopRecorder = null;
        rec.onstop = () => resolve({ silence: silence || !spoke });
        if (rec.state !== "inactive") rec.stop(); else resolve({ silence: true });
      };
      this._stopRecorder = () => stop(true);
      const tick = () => {
        analyser.getFloatTimeDomainData(buf);
        let sum = 0;
        for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
        const rms = Math.sqrt(sum / buf.length);
        const now = performance.now();
        if (rms > 0.02) { spoke = true; lastVoice = now; onInterim?.("Listening…"); }
        if (spoke && now - lastVoice > END_OF_SPEECH_MS) return stop(false);
        if (!spoke && now - started > NO_SPEECH_MS) return stop(true);
        if (now - started > MAX_ANSWER_MS) return stop(false);
        raf = requestAnimationFrame(tick);
      };
      rec.start();
      tick();
    });
    if (result.silence || this.cancelled) { ctx.close(); return this.cancelled ? { cancelled: true } : { silence: true }; }

    onInterim?.("Transcribing…");
    // Send 16 kHz mono WAV: universally accepted by STT providers, unlike WebM/Opus.
    const wav = await toWav16k(new Blob(parts, { type: rec.mimeType || "audio/webm" }), ctx);
    ctx.close();
    const fd = new FormData();
    fd.append("audio", wav, "speech.wav");
    fd.append("lang", lang);
    fd.append("call_id", this.callId || "");
    const r = await fetch("/api/stt", { method: "POST", body: fd, headers: { "X-Astra": "1" } });
    if (!r.ok) throw new Error(`stt-${r.status}`);
    const j = await r.json();
    return j.transcript ? { text: j.transcript, confidence: null } : { silence: true };
  }
}

async function toWav16k(blob, ctx) {
  const decoded = await ctx.decodeAudioData(await blob.arrayBuffer());
  const rate = 16000;
  const off = new OfflineAudioContext(1, Math.ceil(decoded.duration * rate), rate);
  const src = off.createBufferSource();
  src.buffer = decoded;
  src.connect(off.destination);
  src.start();
  const pcm = (await off.startRendering()).getChannelData(0);
  const out = new DataView(new ArrayBuffer(44 + pcm.length * 2));
  const str = (o, s) => [...s].forEach((c, i) => out.setUint8(o + i, c.charCodeAt(0)));
  str(0, "RIFF"); out.setUint32(4, 36 + pcm.length * 2, true); str(8, "WAVE"); str(12, "fmt ");
  out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, 1, true);
  out.setUint32(24, rate, true); out.setUint32(28, rate * 2, true); out.setUint16(32, 2, true);
  out.setUint16(34, 16, true); str(36, "data"); out.setUint32(40, pcm.length * 2, true);
  for (let i = 0; i < pcm.length; i++) {
    const v = Math.max(-1, Math.min(1, pcm[i]));
    out.setInt16(44 + i * 2, v < 0 ? v * 0x8000 : v * 0x7fff, true);
  }
  return new Blob([out], { type: "audio/wav" });
}
