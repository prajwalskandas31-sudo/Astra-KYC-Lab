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
PREROLL_MS = 300                                                        # audio kept from just before speech started
RATES = (8000, 16000, 24000)                                            # the sample rates Exotel streams
MAX_PAYLOAD = 100 * 1024                                                # Exotel's largest media chunk
LEAD_MS = 400                                                           # how far ahead of real time we send audio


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


@dataclass
class Hooks:
    """Supplied by main.py. The sync ones run in a worker thread (they use the database and the language model)."""
    begin: Callable[[dict], tuple[str, Reply] | None]       # start info -> (call id, first line), None = refuse
    turn: Callable[[str, str, bool], Reply]                 # (call id, transcript, silence) -> next line
    end: Callable[[str, str], None]                         # (call id, reason): the caller hung up / stream stopped
    stt: Callable[[bytes, str | None], Awaitable[str]]      # (wav bytes, language or None to detect) -> transcript
    tts: Callable[[str, str, int, float], Awaitable[bytes]]  # (text, lang, sample rate, pace) -> 16-bit PCM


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


def resample(pcm: bytes, src: int, dst: int) -> bytes:
    """Linear-interpolation resampling of 16-bit mono PCM. Good enough for speech on a phone line."""
    if src == dst or not pcm:
        return pcm
    a = _samples(pcm)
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
    return resample(frames, rate, want_rate)


def chunk_bytes(rate: int) -> int:
    """Exotel wants chunks of at least 3.2 KB, in multiples of 320 bytes: ~100 ms, never under 3200 bytes."""
    n = max(3200, int(rate * 2 * 0.1))
    return n - n % 320


# ------------------------------------------------------------------ end-of-speech detection
class Listener:
    """Energy-based voice activity detection on 16-bit PCM, with an adaptive noise floor."""

    def __init__(self, rate: int):
        self.rate = rate
        self.noise = float(MIN_LEVEL) / NOISE_FACTOR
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
        return max(MIN_LEVEL, self.noise * NOISE_FACTOR)

    def loud(self, pcm: bytes) -> bool:
        level = rms(pcm)
        is_loud = level > self.threshold()
        if not is_loud:   # follow the line noise slowly, only while nobody is speaking
            self.noise = 0.95 * self.noise + 0.05 * level
        return is_loud

    def barge_in(self, pcm: bytes) -> bool:
        """While Astra speaks: has the caller been talking for BARGE_IN_MS?"""
        if self.loud(pcm):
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


# ------------------------------------------------------------------ one call
class Session:
    def __init__(self, ws, hooks: Hooks, params: dict):
        self.ws = ws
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
            if len(piece) < size:    # pad the last chunk with silence to a valid size
                piece = piece + bytes(size - len(piece))
            await self._send({"event": "media", "stream_sid": self.stream_sid,
                              "media": {"payload": self._encode(piece)}})
            sent_ms += len(piece) / bytes_per_ms
            ahead = sent_ms - (time.monotonic() - t0) * 1000
            if ahead > LEAD_MS:
                await asyncio.sleep((ahead - LEAD_MS) / 1000)
        self.mark_seq += 1
        name = f"astra-{self.mark_seq}"
        self.mark_waiting = name
        self.mark_done.clear()
        await self._send({"event": "mark", "stream_sid": self.stream_sid, "mark": {"name": name}})
        remaining = max(0.0, sent_ms / 1000 - (time.monotonic() - t0))
        try:   # if Exotel never echoes the mark, carry on once the audio must have finished
            await asyncio.wait_for(self.mark_done.wait(), timeout=remaining + 2.0)
        except asyncio.TimeoutError:
            pass
        self.mark_waiting = None

    async def _speak(self, reply: Reply) -> None:
        """Say a line, then listen (or close the stream if the call has ended)."""
        self.reply = reply
        self.mode = "speaking"
        pace = 0.85 if reply.slow else 1.0
        parts = [p for p in (reply.parts or []) if p.get("text")] or [{"lang": reply.lang, "text": reply.text}]
        try:
            audio = b""
            for p in parts:
                if (p.get("text") or "").strip():
                    audio += await self.hooks.tts(p["text"], p.get("lang") or reply.lang, self.rate, pace)
            if audio:
                await self._play(audio)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.warning("Call %s: could not speak (%s)", self.call_id, e)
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
            try:
                lang = None if (self.reply and self.reply.detect_lang) else (self.reply.lang if self.reply else None)
                text = (await self.hooks.stt(to_wav(pcm, self.rate), lang)).strip()
            except Exception as e:
                log.warning("Call %s: speech-to-text failed (%s)", self.call_id, e)
                text = ""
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

    def _start_turn(self, pcm: bytes | None, digits: str = "") -> None:
        if self.turn_task and not self.turn_task.done():
            return
        self.turn_task = asyncio.create_task(self._turn(pcm, digits))

    # ---- incoming
    async def on_start(self, msg: dict) -> bool:
        start = msg.get("start") or {}
        self.stream_sid = msg.get("stream_sid") or start.get("stream_sid") or ""
        fmt = start.get("media_format") or {}
        try:
            rate = int(fmt.get("sample_rate") or self.params.get("sample-rate") or 8000)
        except (TypeError, ValueError):
            rate = 8000
        self.rate = rate if rate in RATES else 8000   # only rates Exotel offers: an odd one cannot stretch the caps
        enc = str(fmt.get("encoding") or "").lower()
        self.ulaw = "law" in enc
        self.listener = Listener(self.rate)
        info = {"call_sid": start.get("call_sid") or "", "from": start.get("from") or "", "to": start.get("to") or "",
                "custom": start.get("custom_parameters") or {}, "params": self.params}
        got = await asyncio.to_thread(self.hooks.begin, info)
        if not got:
            await self.close(1008)
            return False
        self.call_id, first = got
        log.info("Exotel stream %s started for call %s (%s Hz, %s)", self.stream_sid, self.call_id, self.rate,
                 "mu-law" if self.ulaw else "PCM16")
        self.play_task = asyncio.create_task(self._speak(first))
        return True

    def on_media(self, msg: dict) -> None:
        if not self.listener or self.mode in ("starting", "closing"):
            return
        payload = (msg.get("media") or {}).get("payload") or ""
        if not isinstance(payload, str) or len(payload) > MAX_PAYLOAD * 4 // 3 + 4:
            return   # larger than any chunk Exotel sends: ignore it
        try:
            raw = base64.b64decode(payload)
        except Exception:
            return
        pcm = ulaw_to_pcm(raw) if self.ulaw else raw
        if self.mode == "speaking":
            if self.listener.barge_in(pcm) and self.play_task and not self.play_task.done():
                self.play_task.cancel()
                asyncio.create_task(self._send({"event": "clear", "stream_sid": self.stream_sid}))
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
        d = msg.get("dtmf") or {}
        digit = str(d.get("digit") or msg.get("digit") or "").strip()
        if digit and self.mode in ("listening", "speaking"):
            if self.play_task and not self.play_task.done():
                self.play_task.cancel()
                asyncio.create_task(self._send({"event": "clear", "stream_sid": self.stream_sid}))
            if self.listener:
                self.listener.reset()
            self._start_turn(None, digits=digit)

    def on_mark(self, msg: dict) -> None:
        name = (msg.get("mark") or {}).get("name")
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

    async def run(self) -> None:
        reason = "stream closed"
        try:
            while not self.closed:
                try:
                    raw = await self.ws.receive_text()
                except Exception:
                    reason = "callended"
                    break
                try:
                    msg = json.loads(raw)
                except ValueError:
                    continue
                ev = msg.get("event")
                if ev == "start":
                    if not await self.on_start(msg):
                        return
                elif ev == "media":
                    self.on_media(msg)
                elif ev == "dtmf":
                    self.on_dtmf(msg)
                elif ev == "mark":
                    self.on_mark(msg)
                elif ev == "stop":
                    reason = str((msg.get("stop") or {}).get("reason") or "stopped")
                    break
        finally:
            for t in (self.play_task, self.turn_task):
                if t and not t.done():
                    t.cancel()
            if self.call_id:
                try:
                    await asyncio.to_thread(self.hooks.end, self.call_id, reason)
                except Exception as e:
                    log.warning("Call %s: could not close the record (%s)", self.call_id, e)
            await self.close(1000)
