// Barge-in detector: keeps the microphone open while Astra speaks and fires
// onBargeIn() the moment the customer starts talking over her.
//
// Pipeline per 20 ms frame (see docs/TURN_TAKING.md):
//   getUserMedia with the browser's own echo cancellation, noise suppression and
//   auto gain (WebRTC AEC/NS/AGC)  ->  RMS energy  ->  adaptive thresholds  ->
//   "sustained speech" test  ->  onBargeIn()
//
// Robustness against false triggers:
//   * noise floor   : learned continuously from quiet frames (fans, traffic, TV hum)
//   * echo guard    : in "speaker" mode Astra's own voice leaks into the mic, so the
//                     threshold rises with the energy measured while she speaks; the
//                     customer must be clearly louder than that leak
//   * sustained     : >= TRIGGER_MS of speech-level frames in a short window, so a
//                     cough, a click or a door slam doesn't stop Astra
//   * grace period  : ignore the first moments of each utterance (TTS onset burst)
// Whatever slips through is cheap: the server hears "no words" and Astra simply
// carries on from the start of the clause (and switches barge-in off after
// repeated false alarms).
//
// Stopping is local and immediate (no server round trip): the caller passes a
// handler that calls voice.interrupt().
//
// Pre-roll: while Astra speaks, the last PREROLL_KEEP_MS of microphone audio is kept.
// When the customer interrupts, the words that triggered the barge-in are already said
// by the time listening starts; takePreroll() hands them over so they reach
// speech-to-text instead of being lost ("haudu", "stop", "who are you?").

const FRAME_MS = 20;
const TRIGGER_MS = 240;          // sustained speech needed to count as a barge-in
const WINDOW_FRAMES = 15;        // 300 ms sliding window ...
const NEED_FRAMES = TRIGGER_MS / FRAME_MS; // ... of which this many must be speech
const ABS_MIN = 0.012;           // never trigger below this RMS (silence / hiss)
const SNR = 3.2;                 // speech must be this many times the noise floor
const ECHO_FACTOR = 2.2;         // speaker mode: and this many times Astra's leak
const GRACE_MS = { headset: 150, speaker: 600 };
const ECHO_HISTORY = 75;         // ~1.5 s of frames to estimate Astra's leak level
const PREROLL_KEEP_MS = 1500;    // audio kept from before the barge-in fired

export const BARGE_MODES = {
  speaker: "Speakers (echo-safe)",
  headset: "Headset (more sensitive)",
  off: "Off (Astra always finishes)",
};

export class BargeInDetector {
  constructor() {
    this.mode = "speaker";
    this.onBargeIn = null;   // () => void
    this.onLevel = null;     // (rms, threshold) => void, for a level meter
    this.ready = false;
    this._armed = false;
    this._armedAt = 0;
    this._floor = 0.005;
    this._echo = [];
    this._hits = [];
    this._ctx = null;
    this._timer = null;
    this._stream = null;
    this._ring = [];         // recent PCM chunks (Float32Array) while armed
    this._ringMs = 0;
    this._capture = false;   // keep filling the ring (armed, or just fired and not yet taken)
  }

  async start() {
    if (this.ready) return true;
    try {
      this._stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
    } catch {
      return false;
    }
    this._ctx = new (window.AudioContext || window.webkitAudioContext)();
    const src = this._ctx.createMediaStreamSource(this._stream);
    this._analyser = this._ctx.createAnalyser();
    this._analyser.fftSize = 512;
    src.connect(this._analyser); // analysis only: never routed to the speakers
    // Pre-roll recorder. A ScriptProcessor only runs when connected to the output, so it goes
    // through a muted gain node: nothing the microphone hears is ever played back.
    if (this._ctx.createScriptProcessor) {
      const proc = this._ctx.createScriptProcessor(2048, 1, 1);
      const mute = this._ctx.createGain();
      mute.gain.value = 0;
      src.connect(proc);
      proc.connect(mute);
      mute.connect(this._ctx.destination);
      proc.onaudioprocess = (e) => this._keep(e.inputBuffer.getChannelData(0));
      this._proc = proc;
    }
    this._buf = new Float32Array(this._analyser.fftSize);
    // setInterval, not requestAnimationFrame: keeps running if the tab loses focus
    this._timer = setInterval(() => this._frame(), FRAME_MS);
    this.ready = true;
    return true;
  }

  stop() {
    clearInterval(this._timer);
    this._stream?.getTracks().forEach((t) => t.stop());
    this._ctx?.close().catch(() => {});
    this.ready = false;
    this._armed = false;
  }

  // Astra starts an utterance: start watching for the customer.
  arm() {
    if (!this.ready || this.mode === "off") return;
    this._ctx.resume?.();
    this._armed = true;
    this._armedAt = performance.now();
    this._echo = [];
    this._hits = [];
    this._ring = [];
    this._ringMs = 0;
    this._capture = true;
  }

  _keep(chunk) {
    if (!this._capture) return;
    this._ring.push(new Float32Array(chunk));
    this._ringMs += (chunk.length / this._ctx.sampleRate) * 1000;
    while (this._ring.length > 1 && this._ringMs - (this._ring[0].length / this._ctx.sampleRate) * 1000 >= PREROLL_KEEP_MS) {
      this._ringMs -= (this._ring.shift().length / this._ctx.sampleRate) * 1000;
    }
  }

  // The audio from just before and during the barge-in: {pcm: Float32Array, rate} or null.
  // Taking it ends the capture; the next arm() starts a fresh one.
  takePreroll() {
    this._capture = false;
    if (!this._ring.length || !this._ctx) return null;
    const pcm = new Float32Array(this._ring.reduce((n, c) => n + c.length, 0));
    let o = 0;
    for (const c of this._ring) { pcm.set(c, o); o += c.length; }
    this._ring = [];
    this._ringMs = 0;
    return { pcm, rate: this._ctx.sampleRate };
  }

  disarm(keepCapture = false) {
    this._armed = false;
    this._hits = [];
    if (!keepCapture) { this._capture = false; this._ring = []; this._ringMs = 0; }
  }

  _rms() {
    this._analyser.getFloatTimeDomainData(this._buf);
    let sum = 0;
    for (let i = 0; i < this._buf.length; i++) sum += this._buf[i] * this._buf[i];
    return Math.sqrt(sum / this._buf.length);
  }

  _echoLevel() {
    if (this._echo.length < 10) return Infinity; // not enough evidence yet: don't trigger
    const sorted = [...this._echo].sort((a, b) => a - b);
    return sorted[Math.floor(sorted.length * 0.6)];
  }

  _frame() {
    const rms = this._rms();
    let threshold = Math.max(ABS_MIN, this._floor * SNR);
    if (!this._armed) {
      // Quiet moments teach the noise floor (rises slowly, falls quickly).
      if (rms < threshold) this._floor = rms < this._floor ? this._floor * 0.8 + rms * 0.2 : this._floor * 0.98 + rms * 0.02;
      this.onLevel?.(rms, threshold);
      return;
    }
    const since = performance.now() - this._armedAt;
    const grace = GRACE_MS[this.mode] ?? 300;
    if (this.mode === "speaker") {
      // While Astra talks, what the mic hears is mostly her own voice leaking back.
      // Learn that level; skip frames that are clearly someone louder (likely the customer).
      const echo = this._echoLevel();
      if (since < grace || rms < echo * ECHO_FACTOR) {
        this._echo.push(rms);
        if (this._echo.length > ECHO_HISTORY) this._echo.shift();
      }
      threshold = Math.max(threshold, echo * ECHO_FACTOR);
    }
    this.onLevel?.(rms, threshold);
    if (since < grace) return;
    this._hits.push(rms > threshold ? 1 : 0);
    if (this._hits.length > WINDOW_FRAMES) this._hits.shift();
    const hits = this._hits.reduce((a, b) => a + b, 0);
    if (hits >= NEED_FRAMES) {
      this.disarm(true);   // keep the speech that triggered it for takePreroll()
      this.onBargeIn?.();
    }
  }
}
