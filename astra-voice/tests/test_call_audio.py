"""Phone-call audio: no hiss from rate conversion, no dead air between sentences, and Astra speaking as soon as the
caller answers (the opening line is made while the phone rings)."""

import array
import asyncio
import base64
import math
import time

import pytest

from server import exotel_stream as xs
from server import main, providers
from tests.test_exotel_breakit import FakeWS, Fake, greeted, quiet
from tests.test_twilio_stream import twilio_start


def _tone(freq, rate, secs=0.25, amp=12000):
    return array.array("h", (int(amp * math.sin(2 * math.pi * freq * i / rate)) for i in range(int(rate * secs)))).tobytes()


def _db_at(pcm, rate, f, amp=12000):
    a = array.array("h")
    a.frombytes(pcm)
    n = len(a)
    re = sum(a[i] * math.cos(2 * math.pi * f * i / rate) for i in range(n))
    im = sum(a[i] * math.sin(2 * math.pi * f * i / rate) for i in range(n))
    return 20 * math.log10(max(2 * math.hypot(re, im) / n, 1e-3) / amp)


# ------------------------------------------------------------------ rate conversion
@pytest.mark.parametrize("src", [24000, 22050, 16000])
def test_lowering_the_rate_keeps_the_voice_and_drops_the_hiss(src):
    for f in (300, 1000, 3000):   # the telephone speech band comes through at full level
        assert _db_at(xs.resample(_tone(f, src), src, 8000), 8000, f) > -1.5, f
    for f in (5000, 6000, 7000):  # "s", "sh", breath above 4 kHz must not fold back into the call
        if f < src / 2:
            heard_at = abs(((f + 4000) % 8000) - 4000)
            assert _db_at(xs.resample(_tone(f, src), src, 8000), 8000, heard_at) < -50, f


def test_raising_the_rate_and_odd_inputs_still_work():
    up = xs.resample(_tone(1000, 8000), 8000, 16000)
    assert len(up) == 2 * len(_tone(1000, 8000))
    assert xs.resample(b"", 24000, 8000) == b""
    assert len(xs.resample(b"\x01\x00", 24000, 8000)) == 2
    loud = array.array("h", [32767, -32768] * 600).tobytes()   # never wraps around
    out = array.array("h")
    out.frombytes(xs.resample(loud, 24000, 8000))
    assert max(out) <= 32767 and min(out) >= -32768


# ------------------------------------------------------------------ no dead air
def test_all_sentences_are_asked_for_at_once_and_played_in_order():
    class Slow(Fake):
        async def tts(self, text, lang, rate, pace):
            self.tts_calls.append((text, time.monotonic()))
            await asyncio.sleep(0.4)
            return quiet(50, rate) + text[:1].encode() * 2

    fake = Slow(first="One is here. Two is here. Three is here.")
    fake.first = xs.Reply(text="x", lang="en", wait=2, parts=[{"lang": "en", "text": "One is here."},
                                                              {"lang": "en", "text": "Two is here."},
                                                              {"lang": "en", "text": "Three is here."}])

    async def go():
        ws = FakeWS()
        s = xs.Session(ws, fake.hooks(), {}, dialect="twilio")
        task = asyncio.create_task(s.run())
        t0 = time.monotonic()
        ws.push(twilio_start("call-1", "t"))
        await greeted(ws)
        while len(ws.events("mark")) < 3:
            await asyncio.sleep(0.01)
        took = time.monotonic() - t0
        ws.push({"event": "stop", "streamSid": "MZ1", "stop": {}})
        await asyncio.wait_for(task, 5)
        return ws, took

    ws, took = asyncio.run(go())
    starts = [t for _, t in fake.tts_calls]
    assert max(starts) - min(starts) < 0.2, "sentences were made one after another"
    assert took < 1.0, f"three 0.4 s sentences took {took:.2f}s: made in turn, not together"
    assert [t for t, _ in fake.tts_calls] == ["One is here.", "Two is here.", "Three is here."]


def test_twilio_audio_is_not_padded_with_dead_air():
    fake = Fake(first="Hello.", tts_ms=150)

    async def go():
        ws = FakeWS()
        s = xs.Session(ws, fake.hooks(), {}, dialect="twilio")
        task = asyncio.create_task(s.run())
        ws.push(twilio_start("call-1", "t"))
        await greeted(ws)
        ws.push({"event": "stop", "streamSid": "MZ1", "stop": {}})
        await asyncio.wait_for(task, 5)
        return ws

    ws = asyncio.run(go())
    sent = sum(len(base64.b64decode(m["media"]["payload"])) for m in ws.events("media"))
    assert sent == 8000 * 150 // 1000   # exactly 150 ms of mu-law: no 400 ms of padded silence


def test_exotel_chunks_keep_their_required_size():
    fake = Fake(first="Hello.", tts_ms=150)

    async def go():
        ws = FakeWS()
        s = xs.Session(ws, fake.hooks(), {})
        task = asyncio.create_task(s.run())
        from tests.test_exotel_breakit import start_msg
        ws.push(start_msg())
        await greeted(ws)
        ws.push({"event": "stop", "stop": {"reason": "callended"}})
        await asyncio.wait_for(task, 5)
        return ws

    ws = asyncio.run(go())
    sizes = {len(base64.b64decode(m["media"]["payload"])) for m in ws.events("media")}
    assert all(n >= 3200 and n % 320 == 0 for n in sizes), sizes


# ------------------------------------------------------------------ the opening line is ready when the caller answers
@pytest.fixture
def warm_on(monkeypatch):
    monkeypatch.setenv("ASTRA_TTS_WARM", "on")
    monkeypatch.setenv("VOICE_PROVIDER", "sarvam")
    monkeypatch.setenv("SARVAM_API_KEY", "sk-test")
    asked = []

    async def fake_tts(text, lang, pace=1.0, sample_rate=None):
        asked.append((text, lang, sample_rate))
        await asyncio.sleep(0.05)
        buf = __import__("io").BytesIO()
        import wave
        with wave.open(buf, "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(sample_rate or 8000)
            w.writeframes(quiet(100, sample_rate or 8000))
        return {"audio_base64": base64.b64encode(buf.getvalue()).decode()}

    monkeypatch.setattr(providers, "sarvam_tts", fake_tts)
    main._WARM.clear()
    main._TTS_CACHE.clear()
    yield asked
    main._WARM.clear()
    main._TTS_CACHE.clear()


def _a_customer(db):
    from server.db import Customer
    return db.query(Customer).filter(Customer.id != main.GUEST_ID).first()


def test_the_opening_line_is_made_while_the_phone_rings_and_not_asked_for_again(warm_on):
    from server.db import SessionLocal
    from fastapi.testclient import TestClient
    with TestClient(main.app):
        pass
    with SessionLocal() as db:
        call = main.new_call(db, _a_customer(db), "twilio", "tester", "en", "kyc")
        first = next(t for t in call.turns if t.speaker == "agent")
        reply = main._exotel_reply(call, {"text": first.text, "parts": call.state.get("opening_parts")})
        pieces = xs.speech_pieces(reply)
        db.rollback()
    assert pieces and len(main._WARM) == len(pieces), "the opening was not started while dialling"
    for _, fut in list(main._WARM.values()):   # made on background threads: wait for them before counting
        fut.result(timeout=5)
    made_early = len(warm_on)
    assert made_early == len(pieces)

    async def answer():   # the caller picks up: the stream asks for the same pieces
        return [await main._exotel_tts(t, lang, 8000, xs.speech_pace(reply)) for t, lang in pieces]

    audio = asyncio.run(answer())
    assert all(audio) and len(warm_on) == made_early, "the stream asked Sarvam again for speech already made"


def test_browser_calls_and_switched_off_warming_make_nothing_early(warm_on, monkeypatch):
    from server.db import SessionLocal
    from fastapi.testclient import TestClient
    with TestClient(main.app):
        pass
    with SessionLocal() as db:
        main.new_call(db, _a_customer(db), "browser", "tester", "en", "kyc")
        monkeypatch.setenv("ASTRA_TTS_WARM", "off")
        main.new_call(db, _a_customer(db), "twilio", "tester", "en", "kyc")
        db.rollback()
    assert warm_on == [] and not main._WARM


def test_a_failed_early_attempt_is_made_again_when_the_caller_answers(warm_on, monkeypatch):
    calls = []

    async def flaky(text, lang, pace=1.0, sample_rate=None):
        calls.append(text)
        if len(calls) == 1:
            raise RuntimeError("Sarvam 503")
        return await warm_ok(text, lang, pace, sample_rate)

    import io
    import wave

    async def warm_ok(text, lang, pace, sample_rate):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(8000)
            w.writeframes(quiet(100, 8000))
        return {"audio_base64": base64.b64encode(buf.getvalue()).decode()}

    monkeypatch.setattr(providers, "sarvam_tts", flaky)
    key = ("Hello there.", "en", 8000, 1.0)
    main._WARM[key] = (time.monotonic(), main._WARM_POOL.submit(main._warm_one, "Hello there.", "en", 1.0))
    audio = asyncio.run(main._exotel_tts("Hello there.", "en", 8000, 1.0))
    assert audio and calls == ["Hello there.", "Hello there."]
