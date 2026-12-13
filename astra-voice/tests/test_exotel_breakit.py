"""Trying to break Exotel calls: junk and hostile messages, odd timing, failing speech services, hang-ups at every
moment, duplicate streams, bad credentials, odd numbers, odd audio. Nothing here reaches Exotel or Sarvam.

Most tests drive exotel_stream.Session directly with a fake socket (fast, exact control over what Exotel sends);
the rest go through the real WebSocket route and database."""

import array
import asyncio
import base64
import io
import json
import math
import time
import wave

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from server import exotel_stream as xs
from server import main, telephony
from server.db import Call, Customer, SessionLocal

RATE = 8000


def tone(ms, amp=6000, rate=RATE):
    n = int(rate * ms / 1000)
    return array.array("h", (int(amp * math.sin(2 * math.pi * 440 * i / rate)) for i in range(n))).tobytes()


def quiet(ms, rate=RATE):
    return bytes(2 * int(rate * ms / 1000))


def chunks(pcm, ms=100, rate=RATE):
    size = int(rate * 2 * ms / 1000)
    return [pcm[i:i + size] for i in range(0, len(pcm), size)]


# ------------------------------------------------------------------ a fake Exotel socket and fake services
class FakeWS:
    def __init__(self, auto_mark=True):
        self.q: asyncio.Queue = asyncio.Queue()
        self.sent: list[dict] = []
        self.closed = None
        self.auto_mark = auto_mark

    async def receive(self):
        return await self.q.get()

    async def send_text(self, text):
        if self.closed is not None:
            raise RuntimeError("socket closed")
        m = json.loads(text)
        self.sent.append(m)
        if m["event"] == "mark" and self.auto_mark:
            self.push({"event": "mark", "stream_sid": "s1", "mark": {"name": m["mark"]["name"]}})

    async def close(self, code=1000):
        if self.closed is None:
            self.closed = code
            self.q.put_nowait({"type": "websocket.disconnect"})

    def push(self, obj):
        self.q.put_nowait({"type": "websocket.receive", "text": obj if isinstance(obj, str) else json.dumps(obj)})

    def push_bytes(self, data: bytes):
        self.q.put_nowait({"type": "websocket.receive", "bytes": data})

    def media(self, pcm, ulaw=False):
        self.push({"event": "media", "stream_sid": "s1",
                   "media": {"payload": base64.b64encode(xs.pcm_to_ulaw(pcm) if ulaw else pcm).decode()}})

    def events(self, name):
        return [m for m in self.sent if m["event"] == name]


def start_msg(rate="8000", encoding="audio/x-raw", call_sid="exo-1", **extra):
    start = {"stream_sid": "s1", "call_sid": call_sid, "account_sid": "a", "from": "09000000001",
             "to": "09513886363", "custom_parameters": {}, "media_format":
             {"encoding": encoding, "sample_rate": rate, "bit_rate": "16"}}
    start.update(extra)
    return {"event": "start", "sequence_number": "1", "stream_sid": "s1", "start": start}


class Fake:
    """Hooks whose behaviour each test sets."""

    def __init__(self, first="Hello, this is Astra.", replies=None, stt_text="yes", tts_ms=200):
        self.first = xs.Reply(text=first, lang="en", wait=2)
        self.replies = list(replies or [])
        self.stt_text = stt_text
        self.tts_ms = tts_ms
        self.turns, self.ends, self.stt_calls, self.tts_calls, self.begins = [], [], [], [], []
        self.stt_error = self.tts_error = self.turn_error = None
        self.tts_fail_times = 0
        self.turn_delay = 0.0

    def begin(self, info):
        self.begins.append(info)
        return ("call-1", self.first)

    def turn(self, call_id, text, silence):
        if self.turn_delay:
            time.sleep(self.turn_delay)
        if self.turn_error:
            raise self.turn_error
        self.turns.append((text, silence))
        return self.replies.pop(0) if self.replies else xs.Reply(text="Okay.", lang="en", wait=2)

    def end(self, call_id, reason):
        self.ends.append(reason)

    async def stt(self, wav, lang):
        self.stt_calls.append((len(wav), lang))
        if self.stt_error:
            raise self.stt_error
        return self.stt_text

    async def tts(self, text, lang, rate, pace):
        self.tts_calls.append((text, lang, rate, pace))
        if self.tts_error:
            raise self.tts_error
        if self.tts_fail_times > 0:
            self.tts_fail_times -= 1
            raise RuntimeError("Sarvam 503")
        return quiet(self.tts_ms, rate)

    def hooks(self):
        return xs.Hooks(begin=self.begin, turn=self.turn, end=self.end, stt=self.stt, tts=self.tts)


async def until(pred, timeout=8.0):
    t0 = time.monotonic()
    while not pred():
        if time.monotonic() - t0 > timeout:
            raise AssertionError("timed out waiting")
        await asyncio.sleep(0.01)


def run(fake, script, params=None, ws=None):
    """Run one session with `script(ws, session)` driving it; returns (ws, session)."""
    ws = ws or FakeWS()

    async def go():
        s = xs.Session(ws, fake.hooks(), params or {})
        task = asyncio.create_task(s.run())
        await script(ws, s)
        if not task.done():
            ws.push({"event": "stop", "stop": {"reason": "callended"}})
        await asyncio.wait_for(task, 10)
        return s

    s = asyncio.run(go())
    return ws, s


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(xs, "END_SILENCE_MS", 400)
    xs._ACTIVE.clear()


async def greeted(ws):
    await until(lambda: ws.events("mark"))


async def speak(ws, ms=600, ulaw=False, rate=RATE):
    for c in chunks(quiet(200, rate) + tone(ms, rate=rate) + quiet(700, rate), rate=rate):
        ws.media(c, ulaw)


# ------------------------------------------------------------------ the normal path
def test_greets_listens_answers():
    fake = Fake()

    async def script(ws, s):
        ws.push(start_msg())
        await greeted(ws)
        await speak(ws)
        await until(lambda: fake.turns)
        await until(lambda: len(ws.events("mark")) >= 2)

    ws, _ = run(fake, script)
    assert fake.turns == [("yes", False)]
    assert fake.tts_calls[0][0] == "Hello, this is Astra." and fake.tts_calls[1][0] == "Okay."
    assert fake.ends == ["callended"]
    for m in ws.events("media"):
        assert len(base64.b64decode(m["media"]["payload"])) % 320 == 0
        assert len(base64.b64decode(m["media"]["payload"])) >= 3200
        assert m["stream_sid"] == "s1"


# ------------------------------------------------------------------ junk and hostile messages
@pytest.mark.parametrize("junk", ["not json", "[1,2,3]", "42", "null", '"text"', "{", "{}", '{"event": 5}',
                                  '{"event": "unknown"}', '{"event": "media"}', '{"event": "media", "media": 7}',
                                  '{"event": "media", "media": {"payload": 12}}',
                                  '{"event": "media", "media": {"payload": "%%%not base64%%%"}}',
                                  '{"event": "dtmf", "dtmf": "x"}', '{"event": "mark", "mark": []}',
                                  '{"event": "stop", "stop": "x"}'])
def test_junk_before_and_after_start_never_crashes(junk):
    fake = Fake()

    async def script(ws, s):
        ws.push(junk)
        if junk.startswith('{"event": "stop"'):
            return
        ws.push(start_msg())
        await greeted(ws)
        ws.push(junk)
        await speak(ws)
        await until(lambda: fake.turns)

    run(fake, script)
    if not junk.startswith('{"event": "stop"'):
        assert fake.ends   # once a call opened, its record is always closed


def test_huge_frames_and_binary_garbage_are_ignored():
    fake = Fake()

    async def script(ws, s):
        ws.push("x" * 600_000)
        ws.push_bytes(b"\xff\xfe\x00garbage")
        ws.push_bytes(json.dumps(start_msg()).encode())   # a start sent as a binary frame still works
        await greeted(ws)
        ws.push({"event": "media", "media": {"payload": "A" * 300_000}})   # bigger than any Exotel chunk
        await speak(ws)
        await until(lambda: fake.turns)

    run(fake, script)
    assert len(fake.begins) == 1 and fake.turns == [("yes", False)]


@pytest.mark.parametrize("bad", [{"start": "x"}, {"start": []}, {"start": {"media_format": []}},
                                 {"start": {"media_format": {"sample_rate": {}}}},
                                 {"start": {"custom_parameters": "abc", "call_sid": 123, "from": None}},
                                 {"start": {"custom_parameters": {str(i): "v" * 900 for i in range(50)}}}])
def test_malformed_start_still_opens_one_call_at_a_safe_rate(bad):
    fake = Fake()

    async def script(ws, s):
        ws.push({"event": "start", **bad})
        await greeted(ws)

    _, s = run(fake, script)
    assert s.rate in xs.RATES and len(fake.begins) == 1
    info = fake.begins[0]
    assert isinstance(info["call_sid"], str) and isinstance(info["custom"], dict) and len(info["custom"]) <= 5
    assert all(len(v) <= 256 for v in info["custom"].values())


def test_media_before_start_and_a_second_start_are_ignored():
    fake = Fake()

    async def script(ws, s):
        for c in chunks(tone(500)):
            ws.media(c)
        ws.push(start_msg())
        await greeted(ws)
        ws.push(start_msg(call_sid="exo-2"))
        ws.push(start_msg(call_sid="exo-3"))
        await asyncio.sleep(0.2)

    run(fake, script)
    assert len(fake.begins) == 1 and not fake.turns


def test_stop_without_start_and_disconnect_without_start():
    fake = Fake()

    async def script(ws, s):
        ws.push({"event": "stop", "stop": {"reason": "stopped"}})

    run(fake, script)
    assert not fake.begins and not fake.ends

    async def script2(ws, s):
        await ws.close()

    run(fake, script2)
    assert not fake.ends


# ------------------------------------------------------------------ hang-ups at every moment
@pytest.mark.parametrize("moment", ["greeting", "listening", "thinking", "answering"])
def test_hang_up_at_any_moment_closes_the_record(moment):
    fake = Fake(tts_ms=1500)
    if moment == "thinking":
        fake.turn_delay = 1.0

    async def script(ws, s):
        ws.push(start_msg())
        if moment == "greeting":
            await until(lambda: ws.events("media"))
        else:
            await greeted(ws)
            if moment != "listening":
                await speak(ws)
                if moment == "thinking":
                    await until(lambda: s.mode == "thinking")
                else:
                    await until(lambda: len(ws.events("media")) > 10)
        await ws.close()   # the caller hangs up

    run(fake, script)
    assert len(fake.ends) == 1


def test_socket_dies_while_sending_audio():
    fake = Fake(tts_ms=3000)

    async def script(ws, s):
        ws.push(start_msg())
        await until(lambda: ws.events("media"))
        ws.closed = 1006   # sends now fail, as on a dropped connection
        ws.q.put_nowait({"type": "websocket.disconnect"})

    run(fake, script)
    assert fake.ends == ["callended"]


# ------------------------------------------------------------------ silence, keys, interruptions
def test_a_silent_caller_gets_a_silence_turn():
    fake = Fake()

    async def script(ws, s):
        ws.push(start_msg())
        await greeted(ws)
        for _ in range(25):      # 2.5 s of line hiss, no speech
            ws.media(quiet(100))
            await asyncio.sleep(0.1)
        await until(lambda: fake.turns, timeout=5)

    run(fake, script)
    assert fake.turns[0] == ("", True) and not fake.stt_calls   # no speech-to-text for silence


def test_silence_turn_even_if_exotel_sends_no_audio_at_all():
    fake = Fake()

    async def script(ws, s):
        ws.push(start_msg())
        await greeted(ws)
        await until(lambda: fake.turns, timeout=6)

    run(fake, script)
    assert fake.turns[0] == ("", True)


def test_keypad_digit_becomes_the_answer_and_junk_keys_are_ignored():
    fake = Fake()

    async def script(ws, s):
        ws.push(start_msg())
        await greeted(ws)
        for junk in ({"digit": "12"}, {"digit": "x"}, {"digit": {}}, {"digit": ""}, {}):
            ws.push({"event": "dtmf", "dtmf": junk})
        ws.push({"event": "dtmf", "dtmf": {"digit": "1", "duration": "100"}})
        await until(lambda: fake.turns)
        ws.push({"event": "dtmf", "digit": "2"})     # the flat shape one Exotel page shows
        await until(lambda: len(fake.turns) == 2)

    run(fake, script)
    assert fake.turns == [("1", False), ("2", False)]


def test_a_flood_of_keys_runs_one_turn_at_a_time():
    fake = Fake()
    fake.turn_delay = 0.3

    async def script(ws, s):
        ws.push(start_msg())
        await greeted(ws)
        for _ in range(200):
            ws.push({"event": "dtmf", "dtmf": {"digit": "5"}})
        await until(lambda: fake.turns)
        await asyncio.sleep(0.5)

    run(fake, script)
    assert 1 <= len(fake.turns) <= 3


def test_caller_talks_over_astra():
    fake = Fake(tts_ms=4000)

    async def script(ws, s):
        ws.push(start_msg())
        await until(lambda: len(ws.events("media")) >= 3)
        for c in chunks(tone(900, amp=12000) + quiet(700)):
            ws.media(c)
        await until(lambda: fake.turns)

    ws, _ = run(fake, script)
    assert ws.events("clear"), "Astra should stop talking when interrupted"
    assert fake.turns[0] == ("yes", False)


def test_echo_of_astras_own_voice_does_not_interrupt_her():
    fake = Fake(tts_ms=2500)

    async def script(ws, s):
        ws.push(start_msg())
        await until(lambda: ws.events("media"))
        for c in chunks(tone(1500, amp=700)):   # faint echo: above the listening threshold, below barge-in
            ws.media(c)
        await greeted(ws)

    ws, _ = run(fake, script)
    assert not ws.events("clear")


def test_the_goodbye_is_never_cut_off_and_the_call_closes():
    fake = Fake(replies=[xs.Reply(text="Thank you, goodbye.", lang="en", ended=True)], tts_ms=1500)

    async def script(ws, s):
        ws.push(start_msg())
        await greeted(ws)
        await until(lambda: s.mode == "listening")   # let the (long) greeting finish first
        await speak(ws)
        await until(lambda: len(fake.tts_calls) == 2)
        for c in chunks(tone(1000, amp=15000)):   # caller talks during the goodbye
            ws.media(c)
        ws.push({"event": "dtmf", "dtmf": {"digit": "9"}})
        await until(lambda: ws.closed is not None)

    ws, _ = run(fake, script)
    assert not ws.events("clear") and ws.closed == 1000 and len(fake.turns) == 1   # nothing cut off


def test_mark_never_echoed_still_moves_on():
    fake = Fake(tts_ms=300)

    async def script(ws, s):
        ws.push(start_msg())
        await until(lambda: ws.events("mark"))
        await until(lambda: s.mode == "listening", timeout=5)

    run(fake, script, ws=FakeWS(auto_mark=False))


# ------------------------------------------------------------------ failing speech services and model
def test_speech_to_text_failure_counts_as_silence():
    fake = Fake()
    fake.stt_error = RuntimeError("Sarvam down")

    async def script(ws, s):
        ws.push(start_msg())
        await greeted(ws)
        await speak(ws)
        await until(lambda: fake.turns)

    run(fake, script)
    assert fake.turns == [("", True)]


def test_absurd_transcripts_are_capped():
    fake = Fake(stt_text="word " * 5000)

    async def script(ws, s):
        ws.push(start_msg())
        await greeted(ws)
        await speak(ws)
        await until(lambda: fake.turns)

    run(fake, script)
    assert len(fake.turns[0][0]) <= 1000


def test_text_to_speech_retries_once():
    fake = Fake()
    fake.tts_fail_times = 1

    async def script(ws, s):
        ws.push(start_msg())
        await greeted(ws)

    ws, _ = run(fake, script)
    assert len(fake.tts_calls) == 2 and ws.events("media")


def test_text_to_speech_dead_ends_the_call_instead_of_silence():
    fake = Fake()
    fake.tts_error = RuntimeError("Sarvam key revoked")

    async def script(ws, s):
        ws.push(start_msg())
        await until(lambda: ws.closed is not None, timeout=20)

    ws, _ = run(fake, script)
    assert ws.closed == 1011 and fake.ends


def test_the_model_crashing_ends_the_call_cleanly():
    fake = Fake()
    fake.turn_error = RuntimeError("LLM exploded")

    async def script(ws, s):
        ws.push(start_msg())
        await greeted(ws)
        await speak(ws)
        await until(lambda: ws.closed is not None)

    ws, _ = run(fake, script)
    assert ws.closed == 1011 and fake.ends


def test_begin_crashing_refuses_the_stream():
    fake = Fake()
    fake.begin = lambda info: (_ for _ in ()).throw(RuntimeError("db locked"))

    async def script(ws, s):
        ws.push(start_msg())
        await until(lambda: ws.closed is not None)

    ws, _ = run(fake, script)
    assert ws.closed == 1008 and not fake.ends


def test_a_long_answer_is_spoken_in_pieces():
    long = ("This is a sentence about the form. " * 120).strip()
    fake = Fake(first=long, tts_ms=100)

    async def script(ws, s):
        ws.push(start_msg())
        await until(lambda: len(ws.events("mark")) >= 3, timeout=20)

    run(fake, script)
    assert len(fake.tts_calls) >= 9 and all(len(t[0]) <= 450 for t in fake.tts_calls)
    assert " ".join(t[0] for t in fake.tts_calls).split() == long.split()   # nothing lost or repeated


def test_a_line_in_several_languages_is_spoken_in_each_voice():
    fake = Fake()
    fake.first = xs.Reply(text="", lang="en", parts=[{"lang": "en", "text": "Which language?"},
                                                     {"lang": "kn", "text": "ಯಾವ ಭಾಷೆ?"}, {"text": ""}, "junk"],
                          detect_lang=True, wait=2)

    async def script(ws, s):
        ws.push(start_msg())
        await greeted(ws)
        await speak(ws)
        await until(lambda: fake.turns)

    run(fake, script)
    assert [(t[0], t[1]) for t in fake.tts_calls[:2]] == [("Which language?", "en"), ("ಯಾವ ಭಾಷೆ?", "kn")]
    assert fake.stt_calls[0][1] is None   # language detection while choosing


def test_slow_speech_is_asked_for_when_the_caller_needs_it():
    fake = Fake()
    fake.first = xs.Reply(text="Slowly now.", lang="hi", slow=True, wait=2)

    async def script(ws, s):
        ws.push(start_msg())
        await greeted(ws)

    run(fake, script)
    assert fake.tts_calls[0][1:] == ("hi", RATE, 0.85)


# ------------------------------------------------------------------ audio formats
def test_mulaw_line():
    fake = Fake()

    async def script(ws, s):
        ws.push(start_msg(encoding="audio/x-mulaw"))
        await greeted(ws)
        await speak(ws, ulaw=True)
        await until(lambda: fake.turns)

    ws, s = run(fake, script)
    assert s.ulaw and fake.turns == [("yes", False)]
    assert all(len(base64.b64decode(m["media"]["payload"])) == xs.chunk_bytes(RATE) for m in ws.events("media"))


@pytest.mark.parametrize("rate", [16000, 24000])
def test_wideband_lines(rate):
    fake = Fake()

    async def script(ws, s):
        ws.push(start_msg(rate=str(rate)))
        await greeted(ws)
        await speak(ws, rate=rate)
        await until(lambda: fake.turns)

    _, s = run(fake, script)
    assert s.rate == rate and fake.tts_calls[0][2] == rate


def test_a_constantly_noisy_line_does_not_count_as_endless_speech():
    lis = xs.Listener(RATE)
    noise = array.array("h", (int(3000 * math.sin(i * 1.7)) for i in range(800))).tobytes()
    got = [lis.feed(noise) for _ in range(400)]   # 40 s of loud hum
    assert sum(1 for g in got if g) <= 2


def test_a_never_ending_talker_is_cut_into_turns():
    lis = xs.Listener(RATE)
    got = [lis.feed(c) for c in chunks(tone(45000, amp=9000))]
    lengths = [len(g) / 2 / RATE for g in got if g]
    assert lengths and all(x <= xs.MAX_UTTERANCE_MS / 1000 + 0.5 for x in lengths)


def test_split_for_speech_edge_cases():
    assert xs.split_for_speech("") == [] and xs.split_for_speech("   ") == []
    assert xs.split_for_speech("Short.") == ["Short."]
    no_stops = "word " * 400
    parts = xs.split_for_speech(no_stops)
    assert all(len(p) <= 450 for p in parts) and " ".join(parts).split() == no_stops.split()
    one_blob = "x" * 2000
    parts = xs.split_for_speech(one_blob)
    assert all(len(p) <= 450 for p in parts) and "".join(parts) == one_blob
    hindi = "यह एक वाक्य है। " * 80
    parts = xs.split_for_speech(hindi)
    assert all(len(p) <= 450 for p in parts) and " ".join(parts).split() == hindi.split()


def test_wav_and_pcm_odd_inputs():
    assert xs.rms(b"") == 0.0 and xs.resample(b"", 8000, 16000) == b""
    assert xs.resample(b"\x01\x00", 8000, 16000)            # a single sample survives
    assert len(xs.resample(tone(100), 16000, 8000)) == len(tone(100)) // 2
    assert xs.pcm_to_ulaw(b"\x01\x02\x03") and xs.ulaw_to_pcm(b"") == b""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:   # stereo 22050 Hz, as some voices come back
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(22050)
        w.writeframes(bytes(22050 * 4 // 10))
    assert len(xs.from_wav(buf.getvalue(), 8000)) == 8000 * 2 // 10
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1), w.setsampwidth(1), w.setframerate(8000)
        w.writeframes(bytes(800))
    with pytest.raises(ValueError):
        xs.from_wav(buf.getvalue(), 8000)


# ------------------------------------------------------------------ the real route and database
@pytest.fixture
def exotel_env(monkeypatch):
    for k, v in {"TELEPHONY_PROVIDER": "exotel", "EXOTEL_SID": "astra1", "EXOTEL_API_KEY": "key",
                 "EXOTEL_API_TOKEN": "token", "EXOTEL_SUBDOMAIN": "api.exotel.com", "TELEPHONY_FROM": "+919513886363",
                 "PUBLIC_BASE_URL": "https://voice.example.in", "SARVAM_API_KEY": "sk-test"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("EXOTEL_FLOW_URL", raising=False)
    monkeypatch.setattr(telephony, "GATHER_TIMEOUT", 2)
    with TestClient(main.app):   # start the app once: it creates the tables and seeds the demo customers
        pass

    async def tts(text, lang, rate, pace):
        return quiet(100, rate)

    async def stt(wav, lang):
        return "English"

    monkeypatch.setattr(main, "_exotel_tts", tts)
    monkeypatch.setattr(main, "_exotel_stt", stt)


def _route_start(client, query, start):
    ws_ctx = client.websocket_connect(f"/api/telephony/exotel/stream?{query}")
    ws = ws_ctx.__enter__()
    ws.send_text(json.dumps(start))
    return ws_ctx, ws


def _next(ws, event, limit=300):
    for _ in range(limit):
        m = json.loads(ws.receive_text())
        if m["event"] == event:
            return m
    raise AssertionError(event)


def _outbound_call(db) -> Call:
    cust = db.query(Customer).filter(Customer.id != main.GUEST_ID).first()
    call = main.new_call(db, cust, "exotel", "tester", "en", "kyc")
    db.commit()
    return call


@pytest.mark.parametrize("query", ["", "key=", "key=wrong", "call_id=", "call_id=x", "call_id=x&t=",
                                   "call_id=x&t=" + "0" * 32, "t=abc", "key=hook-secret%00"])
def test_route_refuses_bad_credentials(query, exotel_env):
    with TestClient(main.app) as c:
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect(f"/api/telephony/exotel/stream?{query}") as ws:
                ws.receive_text()


def test_route_refuses_the_key_when_no_secret_is_configured(exotel_env, monkeypatch):
    monkeypatch.delenv("WEBHOOK_SECRET")
    with TestClient(main.app) as c:
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect("/api/telephony/exotel/stream?key=") as ws:
                ws.receive_text()


def test_one_calls_token_cannot_open_another(exotel_env):
    with SessionLocal() as db:
        a, b = _outbound_call(db), _outbound_call(db)
        a_id, b_id = a.id, b.id
    with TestClient(main.app) as c:
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect(f"/api/telephony/exotel/stream?call_id={b_id}&t={telephony.call_token(a_id)}") as ws:
                ws.receive_text()


def test_outbound_call_greets_with_its_own_first_line_and_only_one_stream_at_a_time(exotel_env):
    with SessionLocal() as db:
        call = _outbound_call(db)
        cid, first = call.id, call.turns[0].text
    said = []

    async def tts(text, lang, rate, pace):
        said.append(text)
        return quiet(100, rate)

    main._exotel_tts, saved = tts, main._exotel_tts
    try:
        q = f"call_id={cid}&t={telephony.call_token(cid)}"
        with TestClient(main.app) as c:
            ctx, ws = _route_start(c, q, start_msg(call_sid="exo-out-1"))
            _next(ws, "mark")
            with pytest.raises(WebSocketDisconnect):   # a second stream for the same live call
                with c.websocket_connect(f"/api/telephony/exotel/stream?{q}") as ws2:
                    ws2.send_text(json.dumps(start_msg(call_sid="exo-out-1")))
                    ws2.receive_text()
            ws.send_text(json.dumps({"event": "stop", "stop": {"reason": "callended"}}))
            ctx.__exit__(None, None, None)
    finally:
        main._exotel_tts = saved
    assert said and first.startswith(said[0])   # long greetings are spoken sentence by sentence
    with SessionLocal() as db:
        assert db.get(Call, cid).state["ended"]
    with TestClient(main.app) as c:    # and an ended call never reopens
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect(f"/api/telephony/exotel/stream?call_id={cid}&t={telephony.call_token(cid)}") as ws:
                ws.send_text(json.dumps(start_msg()))
                ws.receive_text()


def test_flow_mode_finds_the_call_by_sid_but_not_old_ones(exotel_env):
    with SessionLocal() as db:
        fresh, old = _outbound_call(db), _outbound_call(db)
        fresh.channel_ref, old.channel_ref = "exo-flow-new", "exo-flow-old"
        from datetime import datetime, timedelta, timezone
        old.started_at = datetime.now(timezone.utc) - timedelta(hours=3)
        db.commit()
        fresh_id, old_id = fresh.id, old.id
    with TestClient(main.app) as c:
        ctx, ws = _route_start(c, "key=hook-secret", start_msg(call_sid="exo-flow-new"))
        _next(ws, "mark")
        ws.send_text(json.dumps({"event": "stop", "stop": {"reason": "stopped"}}))
        ctx.__exit__(None, None, None)
        ctx, ws = _route_start(c, "key=hook-secret", start_msg(call_sid="exo-flow-old"))
        _next(ws, "mark")
        ws.send_text(json.dumps({"event": "stop", "stop": {"reason": "stopped"}}))
        ctx.__exit__(None, None, None)
    with SessionLocal() as db:
        assert db.get(Call, fresh_id).state["ended"]           # the stream attached to the fresh call
        assert not db.get(Call, old_id).state.get("ended")     # the 3-hour-old one was left alone
        assert db.query(Call).filter(Call.channel_ref == "exo-flow-old", Call.started_by == "inbound").count() == 1


@pytest.mark.parametrize("caller", ["+919812345678", "09812345678", "9812345678", "", "anonymous", "+1 (555) 010",
                                    "' OR 1=1 --", "९८१२३४५६७८", "x" * 500])
def test_any_caller_number_rings_in_safely(caller, exotel_env):
    sid = f"exo-in-{abs(hash(caller))}"
    with TestClient(main.app) as c:
        ctx, ws = _route_start(c, "key=hook-secret", start_msg(call_sid=sid, **{"from": caller}))
        _next(ws, "mark")
        ws.send_text(json.dumps({"event": "stop", "stop": {"reason": "callended"}}))
        ctx.__exit__(None, None, None)
    with SessionLocal() as db:
        call = db.query(Call).filter(Call.channel_ref == sid).one()
        assert call.started_by == "inbound" and call.state["ended"]


def test_inbound_is_refused_when_exotel_is_not_the_provider_or_has_no_voice(exotel_env, monkeypatch):
    for change in ({"TELEPHONY_PROVIDER": "twilio"}, {"SARVAM_API_KEY": ""}):
        for k, v in change.items():
            monkeypatch.setenv(k, v)
        with TestClient(main.app) as c:
            with pytest.raises(WebSocketDisconnect):
                ctx, ws = _route_start(c, "key=hook-secret", start_msg(call_sid="exo-refused"))
                try:
                    ws.receive_text()
                finally:
                    ctx.__exit__(None, None, None)
        monkeypatch.setenv("TELEPHONY_PROVIDER", "exotel")
        monkeypatch.setenv("SARVAM_API_KEY", "sk-test")
    with SessionLocal() as db:
        assert db.query(Call).filter(Call.channel_ref == "exo-refused").count() == 0


def test_a_whole_inbound_conversation_over_the_route(exotel_env, monkeypatch):
    # An unknown caller with no form uploaded is handed to staff in the greeting (form_agent._no_forms), so give
    # the organisation one form: the caller then gets the "form or KYC?" menu and a real back-and-forth.
    form = {"id": "f1", "title": "Account opening", "serial": "1",
            "fields": [{"n": 1, "label": "Name", "section": "", "kind": "full_name", "options": []}]}
    monkeypatch.setattr(main, "_call_forms", lambda db, state: [form])
    sid = "exo-in-full"
    with TestClient(main.app) as c:
        ctx, ws = _route_start(c, "key=hook-secret", start_msg(call_sid=sid))
        _next(ws, "mark")
        for _ in range(3):   # three answers in a row
            for ch in chunks(quiet(200) + tone(600) + quiet(900)):
                ws.send_text(json.dumps({"event": "media", "media": {"payload": base64.b64encode(ch).decode()}}))
            _next(ws, "mark")
        ws.send_text(json.dumps({"event": "stop", "stop": {"reason": "callended"}}))
        ctx.__exit__(None, None, None)
    with SessionLocal() as db:
        call = db.query(Call).filter(Call.channel_ref == sid).one()
        customer_turns = [t for t in call.turns if t.speaker == "customer"]
        assert len(customer_turns) == 3 and call.state["ended"]
        seqs = [t.seq for t in call.turns] if hasattr(call.turns[0], "seq") else []
        assert seqs == sorted(seqs)


def _read_until_closed(ws, ctx, seconds=20) -> tuple[list[dict], bool]:
    """Every message until the server closes the socket. (messages, closed); never blocks the suite: if the server
    keeps the line open the read is abandoned after `seconds` and closed=False."""
    import threading
    got, closed = [], threading.Event()

    def read():
        try:
            while True:
                got.append(json.loads(ws.receive_text()))
        except WebSocketDisconnect:
            closed.set()
        except Exception:
            pass

    t = threading.Thread(target=read, daemon=True)
    t.start()
    t.join(seconds)
    return got, closed.is_set()


@pytest.mark.parametrize("said_after", [False, True])
def test_unknown_caller_with_no_form_uploaded_hears_goodbye_and_the_line_is_hung_up(exotel_env, monkeypatch,
                                                                                    said_after):
    """No form is uploaded and the caller is not a known customer: there is nothing Astra can do on the call, so she
    says so, promises a staff call-back and hangs up. The line must really close (never a silent open line), the call
    must be recorded as ended for staff, and anything the caller says after the goodbye must be ignored."""
    monkeypatch.setattr(main, "_call_forms", lambda db, state: [])
    sid = f"exo-in-noform-{said_after}"
    with TestClient(main.app) as c:
        ctx, ws = _route_start(c, "key=hook-secret", start_msg(call_sid=sid, **{"from": "09000000999"}))
        _next(ws, "mark")   # "which language?"
        speech = [json.dumps({"event": "media", "media": {"payload": base64.b64encode(ch).decode()}})
                  for ch in chunks(quiet(200) + tone(600) + quiet(900))]
        for m in speech:     # the caller answers ("English"): Astra now learns there is nothing she can do
            ws.send_text(m)
        if said_after:       # the caller keeps talking over the goodbye
            for m in speech:
                ws.send_text(m)
        got, closed = _read_until_closed(ws, ctx)
        assert closed, "the server kept the line open after saying goodbye"
        try:
            ctx.__exit__(None, None, None)
        except Exception:
            pass
    assert any(m.get("event") == "media" for m in got), "the caller heard no goodbye before the hang-up"
    with SessionLocal() as db:
        call = db.query(Call).filter(Call.channel_ref == sid).one()
        assert call.state["ended"] and call.state["status"] == "Needs human"
        said = [t for t in call.turns if t.speaker == "customer"]
        assert len(said) == 1, f"turns taken after the goodbye: {len(said) - 1}"


# ------------------------------------------------------------------ placing calls: odd inputs and Exotel replies
def test_exotel_number_and_stream_url_forms(exotel_env, monkeypatch):
    assert telephony.exotel_number("+919513886363") == "09513886363"
    assert telephony.exotel_number("09513886363") == "09513886363"
    assert telephony.exotel_number("+15550001111") == "+15550001111"
    assert telephony.stream_url("c1").startswith("wss://voice.example.in/")
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://localhost:3000")
    assert telephony.stream_url(key="k").startswith("ws://localhost:3000/")
    assert any("https" in w for w in telephony.status()["warnings"])


def _post_returning(monkeypatch, response=None, error=None):
    sent = []

    def post(url, data=None, **k):
        sent.append(data)
        if error:
            raise error
        return response

    monkeypatch.setattr(telephony.httpx, "post", post)
    return sent


class _R:
    def __init__(self, code, body=None, text=""):
        self.status_code, self._body, self.text = code, body, text

    def json(self):
        if self._body is None:
            raise ValueError("not json")
        return self._body


@pytest.mark.parametrize("resp,expect_ok,expect_text", [
    (_R(200, {"Call": {"Sid": "abc"}}), True, "abc"),
    (_R(200, None), True, ""),
    (_R(200, {"Call": None}), True, ""),
    (_R(401, {}), False, "401"),
    (_R(403, {"RestException": {"Message": "Number not whitelisted"}}), False, "whitelisted"),
    (_R(500, None, "<html>oops</html>"), False, "500"),
])
def test_exotel_replies_of_every_kind(resp, expect_ok, expect_text, exotel_env, monkeypatch):
    _post_returning(monkeypatch, resp)
    ok, ref = telephony.place_call("9876543210", "c1")
    assert ok == expect_ok and expect_text in ref


def test_exotel_unreachable(exotel_env, monkeypatch):
    import httpx
    _post_returning(monkeypatch, error=httpx.ConnectTimeout("timed out"))
    assert telephony.place_call("9876543210", "c1") == (False, "exotel error")


def test_time_limit_never_exceeds_exotels_four_hours(exotel_env, monkeypatch):
    from server import hours
    sent = _post_returning(monkeypatch, _R(200, {"Call": {"Sid": "x"}}))
    monkeypatch.setattr(hours, "seconds_left", lambda now=None, org_id=None: 9 * 3600)
    telephony.place_call("9876543210", "c1")
    assert sent[0]["TimeLimit"] == 14400


# ------------------------------------------------------------------ hang-up racing a cancelled stream
def test_record_is_closed_even_if_the_stream_is_cancelled_while_closing():
    """The caller hangs up and the stream is cancelled at once (a torn-down socket, a deploy). If closing the
    record was still queued for a worker thread, asyncio used to cancel that job with the stream, leaving the call
    "In progress" for ever. Seen on slow CI machines; forced here with a one-thread pool kept busy."""
    import concurrent.futures
    import threading

    fake = Fake()
    gate = threading.Event()

    async def go():
        loop = asyncio.get_running_loop()
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        loop.set_default_executor(pool)
        ws = FakeWS()
        s = xs.Session(ws, fake.hooks(), {})
        task = asyncio.create_task(s.run())
        ws.push(start_msg())
        await greeted(ws)
        busy = loop.run_in_executor(None, gate.wait, 10)    # the only worker is busy: closing will have to queue
        ws.push({"event": "stop", "stop": {"reason": "callended"}})
        await asyncio.sleep(0.05)                           # the stream reads the stop and queues the closing
        task.cancel()                                       # ...and is cancelled before the job could start
        try:
            await task
        except asyncio.CancelledError:
            pass
        gate.set()
        await busy
        await until(lambda: fake.ends, timeout=5)
        pool.shutdown(wait=True)

    asyncio.run(go())
    assert fake.ends == ["callended"]
    assert "call-1" not in xs._ACTIVE
