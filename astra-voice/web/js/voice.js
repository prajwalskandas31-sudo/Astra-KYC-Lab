// Voice I/O. Demo mode uses the browser Web Speech API (no key); Sarvam mode uses
// the server proxy (/api/tts, /api/stt) and falls back to the browser on any error.

const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
export const canRecognise = Boolean(SR);
export const canSpeak = "speechSynthesis" in window;

const NO_SPEECH_MS = 6000;    // nothing heard for this long -> "couldn't hear you"
const WRITING_NO_SPEECH_MS = 20000; // form help: the customer is writing on paper, so stay quiet longer
const AFTER_BARGE_NO_SPEECH_MS = 4000; // after Astra stopped for a barge-in: room to finish (or restart) the sentence,
                                       // but carry on soon if it was only noise
// How long a pause means "the customer has finished". People expect a reply within
// ~0.5-1 s; waiting longer is what makes a voice bot feel slow. Yes/no questions get
// the short window; dates, codes and addresses (spoken with pauses) get the longer one.
// Not shorter than this: people speaking Kannada, Hindi or Tamil often pause after the first
// word ("naanu ... obbane"), and cutting them there loses the answer.
const ENDPOINT = {
  quick:  { final: 900,  interim: 1400 },
  normal: { final: 1300, interim: 2000 },
};
const MAX_ANSWER_MS = 20000;  // hard cap on one answer
const LOCALES = { en: "en-IN", hi: "hi-IN", kn: "kn-IN", ta: "ta-IN", te: "te-IN",
                  mr: "mr-IN", bn: "bn-IN", gu: "gu-IN", ml: "ml-IN", pa: "pa-IN", or: "or-IN" };
const RATE = 1.0, SLOW_RATE = 0.75; // normal conversational pace; slower on request (accessibility)

export class Voice {
  constructor(provider = "demo") {
    this.provider = provider;
    this.callId = null;
    // Where speech goes. A staff call uses the staff endpoints; a customer's call link (talk.html) points these at
    // /api/talk/* and adds the link's proof (token + call key) to every request.
    this.endpoints = { tts: "/api/tts", stt: "/api/stt" };
    this.extra = {};
    this.cancelled = false;     // listening cancelled (typed answer / hang up)
    this.skipped = false;       // current prompt skipped
    this.lastFallback = null;   // lang spoken romanised for lack of a native voice
    this.ttsBroken = false;     // browser has speechSynthesis but it never produces audio
    this.unsupportedLocales = new Set(); // recogniser locales the browser rejected
    this.onNotice = null;       // (message) => void, for user-visible fallbacks
    this.slow = false;          // customer asked Astra to speak slowly
    this.speaking = false;      // inside speak()
    this.clauseIndex = 0;       // clause (say.clauses[i]) being spoken right now
    this.interrupted = false;   // customer talked over Astra (barge-in)
    this.interruptedAt = null;  // clause index at the moment of the barge-in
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
    // Neural ("Natural") voices sound most human, then Google's, then the old local voices.
    const rank = (v) => (/natural/i.test(v.name) ? 0 : /online|google/i.test(v.name) ? 1 : 2);
    const exact = vs.filter((v) => norm(v) === want).sort((a, b) => rank(a) - rank(b));
    if (exact.length) return exact[0];
    const prefix = vs.filter((v) => norm(v).startsWith(lang + "-") || norm(v) === lang);
    if (prefix.length) return prefix[0];
    if (!allowEnglish) return null;
    return vs.find((v) => norm(v) === "en-in") || vs.find((v) => norm(v).startsWith("en")) || null;
  }

  // Phones (iOS Safari above all) only play audio started by a tap. Called from the "Start" tap: it plays a moment
  // of silence on the one audio element every later line reuses, and wakes the browser's speech voice.
  unlock() {
    try {
      this._player = this._player || new Audio();
      this._player.src = URL.createObjectURL(pcmToWav16k([{ pcm: new Float32Array(1600), rate: 16000 }]));
      this._player.play().catch(() => {});
    } catch {}
    try { if (canSpeak) window.speechSynthesis.speak(new SpeechSynthesisUtterance(" ")); } catch {}
  }

  stopSpeaking() {
    this.skipped = true;
    if (canSpeak) window.speechSynthesis.cancel();
    if (this._audio) { this._audio.pause(); this._audio.onended?.(); this._audio = null; }
  }

  // Barge-in: the customer started talking. Stop at once (no waiting for the sentence to end)
  // and remember which clause was cut, so the server can resume from its start.
  interrupt() {
    if (!this.speaking || this.interrupted) return false;
    this.interrupted = true;
    this.interruptedAt = this.clauseIndex;
    this.stopSpeaking();
    return true;
  }

  // Speaks say.clauses one by one. onClause(i) fires as clause i starts.
  // Resolves {interrupted, at}: at = clause index when the customer barged in.
  async speak(say, lang, onClause) {
    this.lastFallback = null;
    this.skipped = false;
    this.interrupted = false;
    this.interruptedAt = null;
    this.clauseIndex = 0;
    this.speaking = true;
    const clauses = say.clauses && say.clauses.length ? say.clauses : [say];
    try {
      let from = 0;
      if (this.provider === "sarvam") {
        try { await this._speakSarvam(clauses, lang, onClause); from = clauses.length; } catch (e) {
          from = this.clauseIndex;
          if (!this.skipped) console.warn("Sarvam TTS failed, using browser voice", e);
        }
      }
      if (from < clauses.length && !this.skipped) await this._speakBrowser(clauses, lang, onClause, from);
    } finally {
      this.speaking = false;
    }
    return { interrupted: this.interrupted, at: this.interrupted ? this.interruptedAt : null };
  }

  _tts(text, lang) {
    return fetch(this.endpoints.tts, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Astra": "1" },
      body: JSON.stringify({ ...this.extra, text, lang, call_id: this.callId, slow: this.slow }),
    }).then((r) => { if (!r.ok) throw new Error(`TTS ${r.status}`); return r.json(); });
  }

  // One request per clause, the next one fetched while this one plays: the first
  // audio starts sooner than synthesising the whole line, and every clause boundary is known.
  async _speakSarvam(clauses, lang, onClause) {
    let next = this._tts(clauses[0].text, lang);
    for (let i = 0; i < clauses.length; i++) {
      this.clauseIndex = i;
      const { audio_base64, mime } = await next;
      if (this.skipped) return;
      next = i + 1 < clauses.length ? this._tts(clauses[i + 1].text, lang) : null;
      next?.catch(() => {});
      onClause?.(i);
      await new Promise((resolve, reject) => {
        const src = `data:${mime || "audio/wav"};base64,${audio_base64}`;
        const a = this._player || new Audio();
        a.src = src;
        this._audio = a;
        a.onended = resolve;
        a.onerror = reject;
        a.play().catch(reject);
      });
      this._audio = null;
      if (this.skipped) return;
    }
  }

  _wait(ms) {
    return new Promise((resolve) => {
      const t0 = Date.now();
      const iv = setInterval(() => {
        if (this.skipped || Date.now() - t0 >= ms) { clearInterval(iv); resolve(); }
      }, 50);
    });
  }

  get captionsOnly() {
    return !canSpeak || this.ttsBroken || !this.voices.length;
  }

  async _speakBrowser(clauses, lang, onClause, from = 0) {
    await this.voicesReady();
    let voice = null, roman = false;
    if (!this.captionsOnly) {
      voice = this._pick(lang, false);
      if (!voice && lang !== "en") {
        // No Kannada/Hindi voice installed: speak the romanised line with an Indian-English voice.
        voice = this._pick("en");
        roman = true;
        this.lastFallback = lang;
      }
      window.speechSynthesis.cancel();
    }
    if (this.captionsOnly) {
      for (let i = from; i < clauses.length; i++) {
        if (this.skipped) break;
        this.clauseIndex = i;
        onClause?.(i);
        // No usable voice on this machine: show captions and give the reader a moment per clause.
        await this._wait(Math.min(6000, Math.max(1200, clauses[i].text.length * 45)));
      }
      return;
    }
    // Chrome stops long utterances (~15 s), so speak sentence by sentence; but queue them all
    // at once so the browser goes straight from one sentence to the next, like a person
    // talking, instead of pausing while JavaScript hands over each sentence.
    const items = [];
    for (let i = from; i < clauses.length; i++) {
      const text = roman ? clauses[i].roman || clauses[i].text : clauses[i].text;
      const chunks = (text.match(/[^.?!।]+[.?!।]*/g) || [text]).map((c) => c.trim()).filter(Boolean);
      chunks.forEach((chunk, k) => items.push({ text: chunk, clause: i, first: k === 0 }));
    }
    if (items.length && !this.skipped) await this._utterAll(items, voice, lang, onClause);
  }

  _utterAll(items, voice, lang, onClause) {
    return new Promise((resolve) => {
      const synth = window.speechSynthesis;
      let started = false, finished = false, stall = null;
      const done = () => {
        if (finished) return;
        finished = true;
        clearTimeout(stall);
        clearTimeout(startGuard);
        resolve();
      };
      // Chrome sometimes never fires onend. If nothing happens for a generous while (slow Indic
      // voices), cancel and move on, so we never start listening while Astra is still talking.
      const watchdog = (text) => {
        clearTimeout(stall);
        stall = setTimeout(() => { synth.cancel(); done(); }, Math.max(8000, text.length * 200));
      };
      // If speech never starts, this browser's TTS is broken: switch to captions-only for the call.
      const startGuard = setTimeout(() => {
        if (started) return;
        this.ttsBroken = true;
        this.onNotice?.("This browser's text-to-speech is not producing audio, so Astra's lines are shown as captions only. Microsoft Edge or Chrome on Windows/macOS have built-in voices.");
        synth.cancel();
        done();
      }, 4000);
      items.forEach((item, n) => {
        const u = new SpeechSynthesisUtterance(item.text);
        if (voice) { u.voice = voice; u.lang = voice.lang; } else { u.lang = LOCALES[lang] || "en-IN"; }
        u.rate = this.slow ? SLOW_RATE : RATE;
        u.onstart = () => {
          started = true;
          clearTimeout(startGuard);
          watchdog(item.text);
          this.clauseIndex = item.clause;
          if (item.first) onClause?.(item.clause);
        };
        const last = n === items.length - 1;
        u.onend = () => { if (last || this.skipped) done(); };
        // cancel() (barge-in, skip) fires onerror "interrupted"/"canceled" on the queued ones
        u.onerror = () => { if (last || this.skipped || !started) done(); };
        synth.speak(u);
      });
      this.clauseIndex = items[0].clause;
      watchdog(items[0].text);
    });
  }

  cancelListening() {
    this.cancelled = true;
    try { this._rec?.abort(); } catch {}
    this._stopRecorder?.();
  }

  // Resolves {text, confidence} | {silence: true} | {cancelled: true}.
  // Rejects with Error(code) only for problems the user must fix (mic blocked, no mic, no recogniser).
  // opts.quick: a yes/no question, so a short pause ends the answer.
  // opts.afterBargeIn: Astra just stopped because the mic fired; if nobody speaks, give up sooner.
  // opts.preroll: {pcm, rate} the customer said while interrupting (server speech-to-text only:
  //   the browser's recogniser cannot be fed audio, so there it starts at the moment of the barge-in).
  async listen(lang, locale, onInterim, opts = {}) {
    this.cancelled = false;
    const timing = {
      ...(opts.quick ? ENDPOINT.quick : ENDPOINT.normal),
      noSpeech: opts.afterBargeIn ? AFTER_BARGE_NO_SPEECH_MS : opts.writing ? WRITING_NO_SPEECH_MS : NO_SPEECH_MS,
    };
    timing.max = MAX_ANSWER_MS + (opts.writing ? WRITING_NO_SPEECH_MS : 0);
    if (this.provider === "sarvam") {
      try { return await this._listenRecorded(lang, onInterim, timing, opts.preroll); } catch (e) {
        if (e.message === "not-allowed" || e.message === "audio-capture") throw e;
        console.warn("Sarvam STT failed, using browser recognition", e);
      }
    }
    if (this.unsupportedLocales.has(locale)) locale = "en-IN";
    for (let attempt = 0; ; attempt++) {
      try {
        return await this._listenBrowser(locale, onInterim, timing);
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

  _listenBrowser(locale, onInterim, timing) {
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
          arm(interim ? timing.interim : timing.final);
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
          if (Date.now() - started < timing.noSpeech) { try { startOnce(); } catch { finish({ silence: true }); } }
          else finish({ silence: true });
        };
        rec.start();
      };

      arm(timing.noSpeech);
      hardCap = setTimeout(() => finish(heard ? answer() : { silence: true }), timing.max);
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

  // Records raw audio (not MediaRecorder): the barge-in pre-roll can go in front of it, and there is
  // no compressed format to decode afterwards.
  async _listenRecorded(lang, onInterim, timing, preroll = null) {
    const stream = await this._getStream();
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const src = ctx.createMediaStreamSource(stream);
    const proc = ctx.createScriptProcessor(2048, 1, 1);
    const mute = ctx.createGain();
    mute.gain.value = 0;   // the processor must reach the output to run; never play the mic back
    src.connect(proc);
    proc.connect(mute);
    mute.connect(ctx.destination);
    const segments = preroll && preroll.pcm.length ? [{ pcm: preroll.pcm, rate: preroll.rate }] : [];

    const result = await new Promise((resolve) => {
      const started = performance.now();
      // The barge-in already heard speech: the answer has begun, so a pause now ends it.
      let spoke = segments.length > 0, lastVoice = started, over = false;
      if (spoke) onInterim?.("Listening…");
      const stop = (silence) => {
        if (over) return;
        over = true;
        clearInterval(guard);
        proc.onaudioprocess = null;
        this._stopRecorder = null;
        resolve({ silence: silence || !spoke });
      };
      this._stopRecorder = () => stop(true);
      const check = () => {
        const now = performance.now();
        if (spoke && now - lastVoice > timing.final + 150) return stop(false);
        if (!spoke && now - started > timing.noSpeech) return stop(true);
        if (now - started > timing.max) return stop(false);
      };
      proc.onaudioprocess = (e) => {
        const chunk = new Float32Array(e.inputBuffer.getChannelData(0));
        segments.push({ pcm: chunk, rate: ctx.sampleRate });
        let sum = 0;
        for (let i = 0; i < chunk.length; i++) sum += chunk[i] * chunk[i];
        if (Math.sqrt(sum / chunk.length) > 0.02) { spoke = true; lastVoice = performance.now(); onInterim?.("Listening…"); }
        check();
      };
      const guard = setInterval(check, 100);   // ends the turn even if audio callbacks stall
    });
    src.disconnect();
    proc.disconnect();
    ctx.close();
    if (result.silence || this.cancelled) return this.cancelled ? { cancelled: true } : { silence: true };

    onInterim?.("Transcribing…");
    // Send 16 kHz mono WAV: universally accepted by STT providers.
    const wav = pcmToWav16k(segments);
    const fd = new FormData();
    fd.append("audio", wav, "speech.wav");
    fd.append("lang", lang);
    fd.append("call_id", this.callId || "");
    for (const [k, v] of Object.entries(this.extra)) fd.append(k, v);
    const r = await fetch(this.endpoints.stt, { method: "POST", body: fd, headers: { "X-Astra": "1" } });
    if (!r.ok) throw new Error(`stt-${r.status}`);
    const j = await r.json();
    return j.transcript ? { text: j.transcript, confidence: null } : { silence: true };
  }
}

// Linear resampling is plenty for speech-to-text and keeps this synchronous.
function resample(pcm, from, to) {
  if (from === to) return pcm;
  const out = new Float32Array(Math.floor((pcm.length * to) / from));
  const step = from / to;
  for (let i = 0; i < out.length; i++) {
    const x = i * step, k = Math.floor(x), f = x - k;
    out[i] = pcm[k] * (1 - f) + (pcm[Math.min(k + 1, pcm.length - 1)] || 0) * f;
  }
  return out;
}

export function pcmToWav16k(segments) {
  const rate = 16000;
  const parts = segments.map((s) => resample(s.pcm, s.rate, rate));
  const n = parts.reduce((a, p) => a + p.length, 0);
  const out = new DataView(new ArrayBuffer(44 + n * 2));
  const str = (o, t) => [...t].forEach((c, i) => out.setUint8(o + i, c.charCodeAt(0)));
  str(0, "RIFF"); out.setUint32(4, 36 + n * 2, true); str(8, "WAVE"); str(12, "fmt ");
  out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, 1, true);
  out.setUint32(24, rate, true); out.setUint32(28, rate * 2, true); out.setUint16(32, 2, true);
  out.setUint16(34, 16, true); str(36, "data"); out.setUint32(40, n * 2, true);
  let o = 44;
  for (const p of parts) {
    for (let i = 0; i < p.length; i++, o += 2) {
      const v = Math.max(-1, Math.min(1, p[i]));
      out.setInt16(o, v < 0 ? v * 0x8000 : v * 0x7fff, true);
    }
  }
  return new Blob([out], { type: "audio/wav" });
}
