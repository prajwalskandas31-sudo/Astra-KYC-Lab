"""Exotel phone calls with speech: the bridge between Exotel's bidirectional "Voicebot" stream and Astra.

Exotel does not turn speech into text for us. It streams the call's raw audio over a WebSocket and plays whatever
audio we send back (https://developer.exotel.com/docs/agentstream/websocket-protocol). So for every turn:

  caller audio --(Exotel media events)--> end-of-speech detection --> Sarvam speech-to-text --> Astra's turn logic
  --> Sarvam text-to-speech --> audio chunks paced in real time --(media events)--> caller

Messages from Exotel: connected, start (stream_sid, call_sid, from, to, custom_parameters, media_format),
media (base64 audio), dtmf, mark (a mark we sent has finished playing), stop (reason stopped | callended).
Messages we send: media {payload}, mark {name}, clear (drop queued audio when the caller talks over Astra).

Audio is 16-bit little-endian mono PCM at the stream's sample rate (8000 by default; ask for 16000 with
?sample-rate=16000 on the stream URL). mu-law is handled too, in case an account streams G.711.

The call logic lives in main.py and is passed in as `Hooks`, so this module only knows audio and turn-taking.
"""

from __future__ import annotations

import array
import asyncio
import base64
import contextvars
import io
import json
import logging
import math
import os
import sys
import time
import wave
from dataclasses import dataclass
from typing import Awaitable, Callable

log = logging.getLogger("astra.exotel")

# ------------------------------------------------------------------ tuning (env, so it can be adjusted on the server)
END_SILENCE_MS = int(os.getenv("EXOTEL_END_SILENCE_MS") or "900")       # this much quiet after speech ends a turn
MIN_SPEECH_MS = int(os.getenv("EXOTEL_MIN_SPEECH_MS") or "250")         # shorter blips (a cough, a click) are ignored
MAX_UTTERANCE_MS = int(os.getenv("EXOTEL_MAX_UTTERANCE_MS") or "20000")  # Sarvam's REST speech-to-text takes <= 30 s
BARGE_IN_MS = int(os.getenv("EXOTEL_BARGE_IN_MS") or "400")             # caller talking this long stops Astra's audio
MIN_LEVEL = int(os.getenv("EXOTEL_MIN_LEVEL") or "500")                 # RMS of 16-bit audio that can count as speech
NOISE_FACTOR = float(os.getenv("EXOTEL_NOISE_FACTOR") or "3.0")         # speech must be this many times the line noise
# Twilio's mu-law phone audio is quieter than Exotel's PCM: a lower floor so soft-spoken callers are heard
TWILIO_MIN_LEVEL = int(os.getenv("TWILIO_MIN_LEVEL") or "300")
STT_RATE = 16000                                                        # audio is sent to speech-to-text at this rate
STT_PEAK = 0.7 * 32767                                                  # quiet callers are raised to about this peak
STT_MAX_GAIN = 8.0                                                      # but never amplified more than this
RETRY_DETECT_MS = 600                                                   # empty transcript of this much speech: try again
PREROLL_MS = 300                                                        # audio kept from just before speech started
RATES = (8000, 16000, 24000)                                            # the sample rates Exotel streams
MAX_PAYLOAD = 100 * 1024                                                # Exotel's largest media chunk
LEAD_MS = 400                                                           # how far ahead of real time we send audio
START_TIMEOUT_S = 15                                                    # a socket that never says which call it is


@dataclass
class Reply:
    """What Astra says next and how to listen afterwards."""
    text: str
    lang: str
    parts: list[dict] | None = None   # [{"lang", "text"}]: one line in several languages, each in its own voice
    ended: bool = False
    slow: bool = False
    wait: int = 6                     # seconds of silence before Astra speaks again
    detect_lang: bool = False         # the caller is choosing a language: let speech-to-text detect it
    step: str = ""                    # the step the answer is for (backup recognition never runs at secret steps)


# end reason when Astra's voice (text-to-speech) failed: a Twilio call then falls back to Twilio's own voice
# (the <Redirect> after <Connect>) instead of being hung up
VOICE_FAILED = "astra-voice-failed"


@dataclass
class Hooks:
    """Supplied by main.py. The sync ones run in a worker thread (they use the database and the language model)."""
    begin: Callable[[dict], tuple[str, Reply] | None]       # start info -> (call id, first line), None = refuse
    turn: Callable[[str, str, bool], Reply]                 # (call id, transcript, silence) -> next line
    end: Callable[[str, str], None]                         # (call id, reason): the caller hung up / stream stopped
    stt: Callable[[bytes, str | None], Awaitable[str]]      # (wav bytes, language or None to detect) -> transcript
    tts: Callable[[str, str, int, float], Awaitable[bytes]]  # (text, lang, sample rate, pace) -> 16-bit PCM
    issue: Callable[[str, str, str], None] | None = None     # (call id, kind, detail): for the issue archive
    stt_backup: Callable[[bytes, str | None, str], Awaitable[str]] | None = None   # (wav, lang, step) -> transcript


# ------------------------------------------------------------------ audio helpers (pure Python: audioop left Python 3.13)
def _ulaw_table() -> list[int]:
    out = []
    for b in range(256):
        u = ~b & 0xFF
        sign, exp, mant = u & 0x80, (u >> 4) & 0x07, u & 0x0F
        mag = ((mant << 3) + 0x84) << exp
        out.append(-(mag - 0x84) if sign else mag - 0x84)
    return out


_ULAW_DEC = _ulaw_table()


def ulaw_to_pcm(data: bytes) -> bytes:
    a = array.array("h", (_ULAW_DEC[b] for b in data))
    if sys.byteorder == "big":
        a.byteswap()
    return a.tobytes()


def pcm_to_ulaw(data: bytes) -> bytes:
    a = array.array("h")
    a.frombytes(data[: len(data) // 2 * 2])
    if sys.byteorder == "big":
        a.byteswap()
    out = bytearray(len(a))
    for i, s in enumerate(a):
        sign = 0x80 if s < 0 else 0
        mag = min(-s if s < 0 else s, 32635) + 0x84
        exp = max(0, mag.bit_length() - 8)
        exp = min(exp, 7)
        mant = (mag >> (exp + 3)) & 0x0F
        out[i] = ~(sign | (exp << 4) | mant) & 0xFF
    return bytes(out)


def _samples(pcm: bytes) -> array.array:
    a = array.array("h")
    a.frombytes(pcm[: len(pcm) // 2 * 2])
    if sys.byteorder == "big":
        a.byteswap()
    return a


def rms(pcm: bytes) -> float:
    a = _samples(pcm)
    if not a:
        return 0.0
    return math.sqrt(sum(s * s for s in a) / len(a))


_LP_ZEROS = 8      # sinc lobes each side of the low-pass filter used when lowering the rate
_LP_PHASES = 64    # fractional positions the filter is precomputed for
_LP_BANKS: dict[tuple[int, int], tuple[int, list[list[float]]]] = {}


def _lowpass_bank(src: int, dst: int) -> tuple[int, list[list[float]]]:
    """Windowed-sinc low-pass taps (cut just under dst/2), one set per fractional input position."""
    key = (src, dst)
    if key not in _LP_BANKS:
        ratio = src / dst
        fc = 0.5 / ratio * 0.9                     # cycles per input sample: passes ~0-3.6 kHz at 8 kHz out
        half = math.ceil(_LP_ZEROS * ratio)
        bank = []
        for p in range(_LP_PHASES):
            frac = p / _LP_PHASES
            taps = []
            for k in range(-half + 1, half + 1):
                d = k - frac
                x = 2 * fc * d
                s = 2 * fc * (math.sin(math.pi * x) / (math.pi * x) if x else 1.0)
                w = 0.42 + 0.5 * math.cos(math.pi * d / half) + 0.08 * math.cos(2 * math.pi * d / half) \
                    if abs(d) < half else 0.0   # Blackman window
                taps.append(s * w)
            total = sum(taps) or 1.0
            bank.append([t / total for t in taps])
        _LP_BANKS[key] = (half, bank)
    return _LP_BANKS[key]


def _downsample(a: array.array, src: int, dst: int) -> array.array:
    """Lower the rate with an anti-aliasing filter. Plain interpolation folds everything above dst/2 (the "s" and
    "sh" of Astra's voice, breath) back into the call at nearly full volume: heard as hiss and crackle."""
    import operator
    half, bank = _lowpass_bank(src, dst)
    padded = [0] * half + a.tolist() + [0] * (half + 1)
    n = max(1, int(len(a) * dst / src))
    step = src / dst
    out = array.array("h", bytes(2 * n))
    mul = operator.mul
    for i in range(n):
        x = i * step
        j = int(x)
        p = int(round((x - j) * _LP_PHASES))
        if p == _LP_PHASES:
            j, p = j + 1, 0
        v = sum(map(mul, padded[j + 1:j + 2 * half + 1], bank[p]))
        out[i] = 32767 if v > 32767 else -32768 if v < -32768 else int(v)
    return out


def resample(pcm: bytes, src: int, dst: int) -> bytes:
    """Resampling of 16-bit mono PCM: filtered when lowering the rate (no aliasing), linear when raising it."""
    if src == dst or not pcm:
        return pcm
    a = _samples(pcm)
    if dst < src:
        out = _downsample(a, src, dst)
        if sys.byteorder == "big":
            out.byteswap()
        return out.tobytes()
    n = max(1, int(len(a) * dst / src))
    step = src / dst
    out = array.array("h", bytes(2 * n))
    last = len(a) - 1
    for i in range(n):
        x = i * step
        j = int(x)
        if j >= last:
            out[i] = a[last]
        else:
            f = x - j
            out[i] = int(a[j] * (1 - f) + a[j + 1] * f)
    if sys.byteorder == "big":
        out.byteswap()
    return out.tobytes()


def for_stt(pcm: bytes, rate: int) -> tuple[bytes, int]:
    """What speech-to-text hears: a quiet caller's voice raised to a clear level (capped, so line noise is not
    blown up), at 16 kHz, the rate the recogniser works best at. Phone audio arrives at 8 kHz and often very soft."""
    a = _samples(pcm)
    if a:
        peak = max(abs(min(a)), abs(max(a)), 1)
        gain = min(STT_MAX_GAIN, STT_PEAK / peak)
        if gain > 1.05:
            a = array.array("h", (max(-32768, min(32767, int(x * gain))) for x in a))
            if sys.byteorder == "big":
                a.byteswap()
            pcm = a.tobytes()
    if rate < STT_RATE:
        return resample(pcm, rate, STT_RATE), STT_RATE
    return pcm, rate


def to_wav(pcm: bytes, rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def from_wav(data: bytes, want_rate: int) -> bytes:
    """16-bit mono PCM at want_rate from a WAV file (stereo is mixed down, other rates resampled)."""
    with wave.open(io.BytesIO(data), "rb") as w:
        ch, width, rate = w.getnchannels(), w.getsampwidth(), w.getframerate()
        frames = w.readframes(w.getnframes())
    if width != 2:
        raise ValueError(f"unsupported WAV sample width {width}")
    if ch == 2:
        a = _samples(frames)
        frames = array.array("h", ((a[i] + a[i + 1]) // 2 for i in range(0, len(a) - 1, 2))).tobytes()
    if rate != want_rate and (rate, want_rate) not in _RATE_NOTED:
        _RATE_NOTED.add((rate, want_rate))
        log.info("Speech audio arrives at %s Hz; converted (filtered) to the line's %s Hz", rate, want_rate)
    return resample(frames, rate, want_rate)


_RATE_NOTED: set[tuple[int, int]] = set()


def chunk_bytes(rate: int) -> int:
    """Exotel wants chunks of at least 3.2 KB, in multiples of 320 bytes: ~100 ms, never under 3200 bytes."""
    n = max(3200, int(rate * 2 * 0.1))
    return n - n % 320


# ------------------------------------------------------------------ end-of-speech detection
class Listener:
    """Energy-based voice activity detection on 16-bit PCM, with an adaptive noise floor."""

    def __init__(self, rate: int, min_level: int | None = None):
        self.rate = rate
        self.min_level = min_level or MIN_LEVEL
        self.noise = float(self.min_level) / NOISE_FACTOR
        self.reset()

    def reset(self) -> None:
        self.buf = bytearray()
        self.pre: list[bytes] = []
        self.speech_ms = 0.0     # loud audio heard in this utterance
        self.quiet_ms = 0.0      # quiet since the last loud chunk
        self.loud_run_ms = 0.0   # consecutive loud audio (for barge-in)
        self.started = False

    def _ms(self, pcm: bytes) -> float:
        return len(pcm) / 2 / self.rate * 1000

    def threshold(self) -> float:
        return max(self.min_level, self.noise * NOISE_FACTOR)

    def loud(self, pcm: bytes, factor: float = 1.0) -> bool:
        level = rms(pcm)
        is_loud = level > self.threshold() * factor
        # follow the line noise: quickly while quiet, very slowly while loud, so a constantly noisy line
        # (traffic, a fan) raises the threshold instead of counting as endless speech. The rates are per 100 ms of
        # audio, not per chunk: Twilio sends 20 ms chunks (Exotel 100 ms), and per-chunk rates made the floor climb
        # five times faster on Twilio, so a soft-spoken caller's words soon stopped counting as speech.
        base = 0.003 if is_loud or (self.started and level > self.noise) else 0.05   # soft syllables mid-sentence
        w = 1 - (1 - base) ** (self._ms(pcm) / 100)                                  # are speech, not line noise
        self.noise = min(20000.0, (1 - w) * self.noise + w * level)
        return is_loud

    def barge_in(self, pcm: bytes) -> bool:
        """While Astra speaks: has the caller been talking for BARGE_IN_MS? Needs louder audio than normal listening,
        so an echo of Astra's own voice on the line does not make her stop."""
        if self.loud(pcm, factor=2.0):
            self.loud_run_ms += self._ms(pcm)
        else:
            self.loud_run_ms = 0
        # keep the barge-in speech itself plus a little before it, so its first words reach speech-to-text
        keep = max(1, int((PREROLL_MS + BARGE_IN_MS) / max(1.0, self._ms(pcm))) + 1)
        self.pre = (self.pre + [pcm])[-keep:]
        return self.loud_run_ms >= BARGE_IN_MS

    def feed(self, pcm: bytes) -> bytes | None:
        """Feed audio while listening. Returns the whole utterance once the caller has stopped speaking."""
        ms = self._ms(pcm)
        loud = self.loud(pcm)
        if not self.started:
            self.pre = (self.pre + [pcm])[-max(1, int(PREROLL_MS / max(1.0, ms))):]
            if loud:
                self.started = True
                self.buf.extend(b"".join(self.pre))
                self.speech_ms = ms
                self.quiet_ms = 0
            return None
        if len(self.buf) + len(pcm) > MAX_UTTERANCE_MS * self.rate * 2 // 1000:   # hard byte cap on one turn
            out = bytes(self.buf)
            self.reset()
            return out if self.speech_ms >= MIN_SPEECH_MS else None
        self.buf.extend(pcm)
        if loud:
            self.speech_ms += ms
            self.quiet_ms = 0
        else:
            self.quiet_ms += ms
        total = len(self.buf) / 2 / self.rate * 1000
        if self.quiet_ms >= END_SILENCE_MS or total >= MAX_UTTERANCE_MS:
            if self.speech_ms < MIN_SPEECH_MS:   # a blip, not speech: keep listening
                self.reset()
                return None
            out = bytes(self.buf)
            self.reset()
            return out
        return None

    def start_from_barge_in(self) -> None:
        """The caller talked over Astra: what they said so far starts the next utterance."""
        self.buf = bytearray(b"".join(self.pre))
        self.started = True
        self.speech_ms = self.loud_run_ms
        self.quiet_ms = 0
        self.loud_run_ms = 0


_UNSET = object()


# ------------------------------------------------------------------ one call
class Session:
    def __init__(self, ws, hooks: Hooks, params: dict, dialect: str = "exotel"):
        self.ws = ws
        # "exotel" (snake_case: stream_sid, call_sid, media_format) or "twilio" Media Streams (camelCase: streamSid,
        # callSid, mediaFormat). Everything else (media, mark, clear, dtmf, stop) has the same shape.
        self.dialect = dialect
        self.sid_key = "streamSid" if dialect == "twilio" else "stream_sid"
        self.hooks = hooks
        self.params = params            # query parameters of the WebSocket URL
        self.stream_sid = ""
        self.rate = 8000
        self.ulaw = False
        self.call_id: str | None = None
        self.mode = "starting"          # starting | speaking | listening | thinking | closing
        self.listener: Listener | None = None
        self.reply: Reply | None = None
        self.listen_since = 0.0
        self.play_task: asyncio.Task | None = None
        self.turn_task: asyncio.Task | None = None
        self.mark_seq = 0
        self.mark_waiting: str | None = None
        self.mark_done = asyncio.Event()
        self.send_lock = asyncio.Lock()
        self.closed = False
        self.speak_failures = 0
        self.hear_failures = 0
        self.end_reason: str | None = None
        self.opened = time.monotonic()

    # ---- sending
    async def _send(self, msg: dict) -> None:
        if self.closed:
            return
        async with self.send_lock:
            await self.ws.send_text(json.dumps(msg))

    def _encode(self, pcm: bytes) -> str:
        return base64.b64encode(pcm_to_ulaw(pcm) if self.ulaw else pcm).decode()

    async def _play(self, pcm: bytes) -> None:
        """Send audio in real time (a little ahead), then a mark; return once Exotel says it finished playing."""
        twilio = self.dialect == "twilio"
        if twilio:   # Twilio takes any size: 100 ms pieces and no padding (a padded 400 ms tail was dead air)
            size = int(self.rate * 2 * 0.1)
        else:
            size = chunk_bytes(self.rate)   # bytes of PCM16 per chunk
            if self.ulaw:   # mu-law is one byte per sample: twice the PCM per chunk keeps the payload a valid size
                size *= 2
        bytes_per_ms = self.rate * 2 / 1000
        t0 = time.monotonic()
        sent_ms = 0.0
        for i in range(0, len(pcm), size):
            piece = pcm[i:i + size]
            if len(piece) % 2:
                piece = piece[:-1]
            if not piece:
                continue
            if len(piece) < size and not twilio:    # Exotel: pad the last chunk with silence to a valid size
                piece = piece + bytes(size - len(piece))
            await self._send({"event": "media", self.sid_key: self.stream_sid,
                              "media": {"payload": self._encode(piece)}})
            sent_ms += len(piece) / bytes_per_ms
            ahead = sent_ms - (time.monotonic() - t0) * 1000
            if ahead > LEAD_MS:
                await asyncio.sleep((ahead - LEAD_MS) / 1000)
        self.mark_seq += 1
        name = f"astra-{self.mark_seq}"
        self.mark_waiting = name
        self.mark_done.clear()
        await self._send({"event": "mark", self.sid_key: self.stream_sid, "mark": {"name": name}})
        remaining = max(0.0, sent_ms / 1000 - (time.monotonic() - t0))
        try:   # if Exotel never echoes the mark, carry on once the audio must have finished
            await asyncio.wait_for(self.mark_done.wait(), timeout=remaining + 2.0)
        except asyncio.TimeoutError:
            pass
        self.mark_waiting = None

    async def _synth(self, text: str, lang: str, pace: float, sem: asyncio.Semaphore) -> bytes:
        """One piece of speech; one retry, so a passing network error does not leave the caller in silence."""
        async with sem:
            for attempt in range(2):
                try:
                    return await self.hooks.tts(text, lang, self.rate, pace)
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    log.warning("Call %s: text-to-speech failed (try %s): %s", self.call_id, attempt + 1, e)
        return b""

    async def _speak(self, reply: Reply) -> None:
        """Say a line, then listen (or close the stream if the call has ended)."""
        self.reply = reply
        self.mode = "speaking"
        pace = speech_pace(reply)
        pieces = speech_pieces(reply)
        spoke = not pieces          # nothing to say counts as fine
        # Every piece's speech is asked for at once and played in order: the next sentence is ready when the one
        # before it ends (asked for one after another, each sentence waited a full speech-service round trip).
        sem = asyncio.Semaphore(TTS_PARALLEL)
        tasks = [asyncio.create_task(self._synth(text, lang, pace, sem)) for text, lang in pieces]
        try:
            for task in tasks:
                audio = await task
                if not audio:
                    continue
                spoke = True
                try:
                    await self._play(audio)
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    log.warning("Call %s: could not send audio (%s)", self.call_id, e)
                    break
        finally:   # interrupted (barge-in, hang-up): drop the speech still being made
            for task in tasks:
                if not task.done():
                    task.cancel()
        self.speak_failures = 0 if spoke else self.speak_failures + 1
        # Astra cannot speak: never sit silent. Twilio has a fallback (its own voice, via the <Redirect> after the
        # stream), so hand over at once; an Exotel call gets one more try, then ends (staff retry it).
        if self.speak_failures >= (1 if self.dialect == "twilio" else 2):
            log.error("Call %s: text-to-speech failed; %s", self.call_id,
                      "falling back to Twilio's voice" if self.dialect == "twilio" else "ending the call")
            self.mode = "closing"
            self.end_reason = VOICE_FAILED
            await self.close(1011)
            return
        if reply.ended:
            self.mode = "closing"
            await asyncio.sleep(0.5)
            await self.close(1000)
            return
        self._listen()

    def _listen(self) -> None:
        self.mode = "listening"
        self.listen_since = time.monotonic()
        if self.listener and not self.listener.started:
            self.listener.reset()

    # ---- turns
    async def _turn(self, pcm: bytes | None, digits: str = "") -> None:
        """One caller turn: speech (or digits, or silence) -> transcript -> Astra -> spoken reply."""
        self.mode = "thinking"
        text, silence = digits, False
        if pcm is not None:
            text = await self._hear(pcm)
            if self.closed:
                return
        if not text:
            silence = True
        try:
            reply = await asyncio.to_thread(self.hooks.turn, self.call_id or "", text, silence)
        except Exception as e:
            log.exception("Call %s: turn failed: %s", self.call_id, e)
            await self.close(1011)
            return
        # speaking is its own task so the caller can interrupt it (barge-in cancels play_task)
        self.play_task = asyncio.create_task(self._speak(reply))

    async def _hear(self, pcm: bytes) -> str:
        """Speech-to-text for one utterance: clearer audio, one retry on an error, and if the call's language heard
        nothing in a real stretch of speech, once more letting the recogniser pick the language (a caller who
        answers "yes" in English on a Kannada call). Twilio calls whose recogniser keeps failing go on with
        Twilio's own speech recognition (the <Redirect> after the stream) instead of mishearing every answer."""
        lang = None if (self.reply and self.reply.detect_lang) else (self.reply.lang if self.reply else None)
        audio, rate = await asyncio.to_thread(for_stt, pcm, self.rate)
        wav = to_wav(audio, rate)
        text, failed = "", True
        for attempt in range(2):
            try:
                text = str(await self.hooks.stt(wav, lang) or "").strip()[:1000]
                failed = False
                break
            except asyncio.CancelledError:
                raise
            except Exception as e:
                log.warning("Call %s: speech-to-text failed (try %s): %s", self.call_id, attempt + 1, e)
        if not failed and not text and lang and len(pcm) / 2 / self.rate * 1000 >= RETRY_DETECT_MS:
            try:
                text = str(await self.hooks.stt(wav, None) or "").strip()[:1000]
            except asyncio.CancelledError:
                raise
            except Exception as e:
                log.warning("Call %s: speech-to-text (language detect) failed: %s", self.call_id, e)
        long_enough = len(pcm) / 2 / self.rate * 1000 >= RETRY_DETECT_MS
        if not text and long_enough and self.hooks.stt_backup:   # Sarvam heard nothing: a second recogniser listens
            try:
                text = str(await self.hooks.stt_backup(wav, lang, self.reply.step if self.reply else "") or "").strip()[:1000]
            except asyncio.CancelledError:
                raise
            except Exception as e:
                log.warning("Call %s: backup speech recognition failed: %s", self.call_id, e)
            if text:
                failed = False
                log.info("Call %s: backup speech recognition heard the caller", self.call_id)
        self.hear_failures = self.hear_failures + 1 if failed else 0
        if not text and self.hooks.issue and self.call_id:
            secs = len(pcm) / 2 / self.rate
            detail = (f"speech-to-text failed on {secs:.1f} s of speech" if failed
                      else f"{secs:.1f} s of speech, no words recognised")
            try:
                await asyncio.to_thread(contextvars.copy_context().run, self.hooks.issue, self.call_id, "not_heard", detail)
            except Exception as e:   # the archive must never take a call down
                log.warning("Call %s: could not log an issue (%s)", self.call_id, e)
        if failed and self.dialect == "twilio" and self.hear_failures >= 2:
            log.error("Call %s: speech-to-text keeps failing; falling back to Twilio's recogniser", self.call_id)
            self.mode = "closing"
            self.end_reason = VOICE_FAILED
            await self.close(1011)
        return text

    def _start_turn(self, pcm: bytes | None, digits: str = "") -> None:
        if self.turn_task and not self.turn_task.done():
            return
        self.turn_task = asyncio.create_task(self._turn(pcm, digits))

    # ---- incoming
    async def on_start(self, msg: dict) -> bool:
        start = _dict(msg.get("start"))
        self.stream_sid = (_str(msg.get("stream_sid")) or _str(start.get("stream_sid"))
                           or _str(msg.get("streamSid")) or _str(start.get("streamSid")))
        fmt = _dict(start.get("media_format") or start.get("mediaFormat"))
        try:
            rate = int(fmt.get("sample_rate") or fmt.get("sampleRate") or self.params.get("sample-rate") or 8000)
        except (TypeError, ValueError):
            rate = 8000
        self.rate = rate if rate in RATES else 8000   # only rates Exotel offers: an odd one cannot stretch the caps
        enc = _str(fmt.get("encoding")).lower()
        self.ulaw = "law" in enc
        self.listener = Listener(self.rate, TWILIO_MIN_LEVEL if self.dialect == "twilio" else None)
        custom = {str(k)[:32]: _str(v, 256) for k, v in list(_dict(start.get("custom_parameters") or start.get("customParameters")).items())[:5]}
        info = {"call_sid": _str(start.get("call_sid")) or _str(start.get("callSid")), "from": _str(start.get("from"), 20),
                "to": _str(start.get("to"), 20), "custom": custom, "params": self.params, "dialect": self.dialect}
        self.mode = "begin"
        ctx = contextvars.copy_context()
        try:
            got = await asyncio.to_thread(ctx.run, self.hooks.begin, info)
        except Exception as e:
            log.exception("Exotel stream: could not start the call (%s)", e)
            got = None
        if got and got[0] in _ACTIVE:
            log.warning("Exotel stream refused: call %s already has a live stream", got[0])
            got = None
        if not got:
            await self.close(1008)
            return False
        self.call_id, first = got
        # What begin set in its worker thread (the call's organisation, so its own Sarvam key is used) must hold for
        # the rest of this stream too: a thread's context changes never reach the task that started it.
        for var, value in ctx.items():
            if var.get(_UNSET) is not value:
                var.set(value)
        _ACTIVE.add(self.call_id)
        log.info("%s stream %s started for call %s (%s Hz, %s)", self.dialect.title(), self.stream_sid, self.call_id, self.rate,
                 "mu-law" if self.ulaw else "PCM16")
        self.play_task = asyncio.create_task(self._speak(first))
        return True

    def on_media(self, msg: dict) -> None:
        if not self.listener or self.mode in ("starting", "closing"):
            return
        payload = _dict(msg.get("media")).get("payload") or ""
        if not isinstance(payload, str) or len(payload) > MAX_PAYLOAD * 4 // 3 + 4:
            return   # larger than any chunk Exotel sends: ignore it
        try:
            raw = base64.b64decode(payload)
        except Exception:
            return
        pcm = ulaw_to_pcm(raw) if self.ulaw else raw
        if self.mode == "speaking":
            if BARGE_IN_MS <= 0 or (self.reply and self.reply.ended):
                return   # barge-in off, or the goodbye: let it finish
            if self.listener.barge_in(pcm) and self.play_task and not self.play_task.done():
                self.play_task.cancel()
                asyncio.create_task(self._send({"event": "clear", self.sid_key: self.stream_sid}))
                self.listener.start_from_barge_in()
                self.mode = "listening"
                self.listen_since = time.monotonic()
            return
        if self.mode != "listening":
            return
        utterance = self.listener.feed(pcm)
        if utterance:
            self._start_turn(utterance)
        elif not self.listener.started and self.reply and \
                time.monotonic() - self.listen_since >= max(2, self.reply.wait):
            self._start_turn(None)   # nobody spoke: Astra prompts again (silence turn)

    def on_dtmf(self, msg: dict) -> None:
        d = _dict(msg.get("dtmf"))
        digit = _str(d.get("digit") or msg.get("digit"), 4).strip()
        if not (len(digit) == 1 and digit in "0123456789*#"):
            return   # Exotel sends one key per event; anything else is not a key press
        if self.reply and self.reply.ended:
            return
        if self.mode in ("listening", "speaking"):
            if self.play_task and not self.play_task.done():
                self.play_task.cancel()
                asyncio.create_task(self._send({"event": "clear", self.sid_key: self.stream_sid}))
            if self.listener:
                self.listener.reset()
            self._start_turn(None, digits=digit)

    def on_mark(self, msg: dict) -> None:
        name = _dict(msg.get("mark")).get("name")
        if name and name == self.mark_waiting:
            self.mark_done.set()

    async def close(self, code: int = 1000) -> None:
        if self.closed:
            return
        self.closed = True
        try:
            await self.ws.close(code=code)
        except Exception:
            pass

    async def _receive(self) -> dict | None:
        """The next JSON object from Exotel, None when the socket is gone. Text or binary frames; junk is skipped.
        Wakes at least once a second so a caller who says nothing still gets a silence turn."""
        while not self.closed:
            try:
                m = await asyncio.wait_for(self.ws.receive(), timeout=1.0)
            except asyncio.TimeoutError:
                self._tick()
                continue
            except Exception:
                return None
            if m.get("type") == "websocket.disconnect":
                return None
            raw = m.get("text")
            if raw is None and m.get("bytes") is not None:
                try:
                    raw = m["bytes"].decode("utf-8")
                except UnicodeDecodeError:
                    continue
            if not raw or len(raw) > MAX_PAYLOAD * 2:
                continue
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            if isinstance(msg, dict):
                return msg
        return None

    def _start_overdue(self) -> bool:
        return self.mode == "starting" and time.monotonic() - self.opened > START_TIMEOUT_S

    def _tick(self) -> None:
        """Silence turn when the caller has said nothing for the reply's wait time (also if Exotel sends no audio)."""
        if self._start_overdue():   # never said which call it is: close (Twilio streams are accepted before that)
            asyncio.create_task(self.close(1008))
            return
        if self.mode == "listening" and self.listener and not self.listener.started and self.reply and \
                time.monotonic() - self.listen_since >= max(2, self.reply.wait):
            self._start_turn(None)

    async def run(self) -> None:
        reason = "stream closed"
        try:
            while not self.closed:
                msg = await self._receive()
                if msg is None:
                    reason = "callended"
                    break
                ev = msg.get("event")
                if self._start_overdue():
                    await self.close(1008)
                    break
                try:
                    if ev == "start":
                        if self.call_id or self.mode != "starting":
                            continue   # a repeated start must not open a second call
                        if not await self.on_start(msg):
                            return
                    elif ev == "media":
                        self.on_media(msg)
                    elif ev == "dtmf":
                        self.on_dtmf(msg)
                    elif ev == "mark":
                        self.on_mark(msg)
                    elif ev == "stop":
                        stop = _dict(msg.get("stop"))
                        reason = str(stop.get("reason") or "stopped")[:40]
                        break
                except Exception as e:   # one odd message must never take the call down
                    log.warning("Call %s: ignored a bad %r message (%s)", self.call_id, ev, e)
                    if ev == "start":
                        await self.close(1011)
                        return
        finally:
            for t in (self.play_task, self.turn_task):
                if t and not t.done():
                    t.cancel()
            if self.call_id:
                _ACTIVE.discard(self.call_id)
                try:
                    await asyncio.shield(self._close_record(self.end_reason or reason))
                except Exception:
                    pass   # logged by the job itself (see _close_record)
            await self.close(1000)

    def _close_record(self, reason: str) -> asyncio.Future:
        """Close the call record in a worker thread, in a way that cancelling this stream cannot stop.

        asyncio.to_thread would queue the job and wait for it; if the stream is cancelled (the caller's socket is
        torn down, a deploy, a restart) while the job is still queued, asyncio cancels the queued job too, and the
        call stays "In progress" for ever. Here the job is handed to the pool now and shielded: a cancellation only
        stops the waiting, never the closing."""
        loop = asyncio.get_running_loop()
        job = loop.run_in_executor(None, contextvars.copy_context().run, self.hooks.end, self.call_id, reason)
        call_id = self.call_id

        def done(f: asyncio.Future) -> None:
            if not f.cancelled() and f.exception() is not None:
                log.warning("Call %s: could not close the record (%s)", call_id, f.exception())
        job.add_done_callback(done)
        return job


def _dict(v) -> dict:
    return v if isinstance(v, dict) else {}


def _str(v, limit: int = 64) -> str:
    return v[:limit] if isinstance(v, str) else (str(v)[:limit] if isinstance(v, (int, float)) else "")


_ACTIVE: set[str] = set()   # calls with a live stream: a second stream for the same call is refused

_SENTENCE_END = ".?!।॥"


def split_for_speech(text: str, limit: int = 450) -> list[str]:
    """Text-to-speech takes at most 1500 characters per request: split long lines at sentence ends (then spaces)."""
    text = (text or "").strip()
    if len(text) <= limit:
        return [text] if text else []
    out, cur = [], ""
    sentences, start = [], 0
    for i, ch in enumerate(text):
        if ch in _SENTENCE_END:
            sentences.append(text[start:i + 1])
            start = i + 1
    sentences.append(text[start:])
    for s in sentences:
        s = s.strip()
        while len(s) > limit:   # one very long sentence: cut at the last space before the limit
            cut = s.rfind(" ", 0, limit)
            cut = cut if cut > limit // 2 else limit
            if cur:
                out.append(cur)
                cur = ""
            out.append(s[:cut].strip())
            s = s[cut:].strip()
        if not s:
            continue
        if cur and len(cur) + 1 + len(s) > limit:
            out.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        out.append(cur)
    return [o for o in out if o]


TTS_PARALLEL = int(os.getenv("ASTRA_TTS_PARALLEL") or "3")   # pieces of one line made at the same time


def speech_pace(reply: Reply) -> float:
    return 0.85 if reply.slow else 1.0


def speech_pieces(reply: Reply) -> list[tuple[str, str]]:
    """(text, language) of each piece of speech a reply is said in, in order. The opening line is made in exactly
    these pieces while the phone rings (main._warm_opening), so the stream finds them ready when the caller answers."""
    parts = [p for p in (reply.parts or []) if isinstance(p, dict) and p.get("text")] or \
        [{"lang": reply.lang, "text": reply.text}]
    return [(t, p.get("lang") or reply.lang) for p in parts for t in split_for_speech(str(p.get("text") or ""))]
