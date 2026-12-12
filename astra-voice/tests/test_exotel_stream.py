"""Exotel speech calls: the Voicebot audio bridge (exotel_stream.py) and how calls are placed and authorised.

No real Exotel or Sarvam request is made: speech-to-text and text-to-speech are replaced with fakes, and the
WebSocket is driven the way Exotel drives it (connected, start, media, mark, stop)."""

import array
import base64
import json
import math

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from server import exotel_stream as xs
from server import main, telephony
from server.db import Call, SessionLocal

RATE = 8000


def _tone(ms: int, amp: int = 6000, rate: int = RATE) -> bytes:
    n = int(rate * ms / 1000)
    return array.array("h", (int(amp * math.sin(2 * math.pi * 440 * i / rate)) for i in range(n))).tobytes()


def _quiet(ms: int, rate: int = RATE) -> bytes:
    return bytes(2 * int(rate * ms / 1000))


def _chunks(pcm: bytes, ms: int = 100, rate: int = RATE):
    size = int(rate * 2 * ms / 1000)
    for i in range(0, len(pcm), size):
        yield pcm[i:i + size]


# ------------------------------------------------------------------ audio helpers
def test_listener_returns_one_utterance_after_the_caller_stops():
    lis = xs.Listener(RATE)
    out = [lis.feed(c) for c in _chunks(_quiet(500) + _tone(800) + _quiet(1200))]
    got = [o for o in out if o]
    assert len(got) == 1
    assert len(got[0]) / 2 / RATE >= 0.8          # the whole utterance (plus a little pre-roll)


def test_listener_ignores_a_short_click():
    lis = xs.Listener(RATE)
    assert not any(lis.feed(c) for c in _chunks(_quiet(300) + _tone(100) + _quiet(1500)))


def test_mulaw_round_trip_and_resampling():
    pcm = _tone(100)
    back = xs.ulaw_to_pcm(xs.pcm_to_ulaw(pcm))
    a, b = array.array("h", pcm), array.array("h", back)
    assert max(abs(x - y) for x, y in zip(a, b)) < 400      # mu-law is lossy, but close
    up = xs.resample(pcm, 8000, 16000)
    assert abs(len(up) - 2 * len(pcm)) <= 4
    wav = xs.to_wav(pcm, 8000)
    assert xs.from_wav(wav, 16000) == xs.resample(pcm, 8000, 16000)


def test_chunks_meet_exotels_size_rules():
    for rate in (8000, 16000, 24000):
        n = xs.chunk_bytes(rate)
        assert n >= 3200 and n % 320 == 0


# ------------------------------------------------------------------ placing a call
@pytest.fixture
def exotel_env(monkeypatch):
    monkeypatch.setenv("TELEPHONY_PROVIDER", "exotel")
    monkeypatch.setenv("EXOTEL_SID", "astra1")
    monkeypatch.setenv("EXOTEL_API_KEY", "key")
    monkeypatch.setenv("EXOTEL_API_TOKEN", "token")
    monkeypatch.setenv("EXOTEL_SUBDOMAIN", "api.exotel.com")
    monkeypatch.setenv("TELEPHONY_FROM", "+919513886363")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://voice.example.in")
    monkeypatch.setenv("SARVAM_API_KEY", "sk-test")
    monkeypatch.delenv("EXOTEL_FLOW_URL", raising=False)


def test_exotel_needs_a_sarvam_key(exotel_env, monkeypatch):
    assert telephony.status()["ready"] and telephony.status()["speech_dialogue"]
    monkeypatch.delenv("SARVAM_API_KEY")
    st = telephony.status()
    assert not st["ready"] and any("SARVAM_API_KEY" in w for w in st["warnings"])


def test_a_call_streams_straight_to_astra(exotel_env, monkeypatch):
    sent = []

    class Ok:
        status_code = 200

        def json(self):
            return {"Call": {"Sid": "exo-sid-1"}}

    monkeypatch.setattr(telephony.httpx, "post", lambda url, data=None, **k: sent.append((url, data)) or Ok())
    ok, ref = telephony.place_call("9876543210", "call-1")
    assert (ok, ref) == (True, "exo-sid-1")
    url, data = sent[0]
    assert url == "https://api.exotel.com/v1/Accounts/astra1/Calls/connect.json"
    assert data["From"] == "+919876543210" and data["CallerId"] == "09513886363"
    assert data["StreamType"] == "bidirectional" and "Url" not in data
    assert data["StreamUrl"].startswith("wss://voice.example.in/api/telephony/exotel/stream?")
    assert f"t={telephony.call_token('call-1')}" in data["StreamUrl"]


def test_with_a_flow_the_call_goes_to_the_flow(exotel_env, monkeypatch):
    monkeypatch.setenv("EXOTEL_FLOW_URL", "https://my.exotel.com/astra1/exoml/start_voice/1420544")
    sent = []

    class Refused:
        status_code = 400
        text = ""

        def json(self):
            return {"RestException": {"Message": "To number is not whitelisted"}}

    monkeypatch.setattr(telephony.httpx, "post", lambda url, data=None, **k: sent.append(data) or Refused())
    ok, why = telephony.place_call("9876543210", "call-2")
    assert not ok and "not whitelisted" in why          # Exotel's own reason reaches staff
    assert sent[0]["Url"].endswith("/1420544") and "StreamUrl" not in sent[0]


# ------------------------------------------------------------------ the stream itself
def test_a_stream_without_a_token_or_key_is_refused():
    with TestClient(main.app) as c:
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect("/api/telephony/exotel/stream?call_id=x&t=wrong") as ws:
                ws.receive_text()


def _media(pcm: bytes) -> str:
    return json.dumps({"event": "media", "stream_sid": "s1",
                       "media": {"chunk": "1", "timestamp": "0", "payload": base64.b64encode(pcm).decode()}})


def _until(ws, event: str, limit: int = 200) -> list[dict]:
    """Messages from Astra up to and including the first `event`."""
    got = []
    for _ in range(limit):
        m = json.loads(ws.receive_text())
        got.append(m)
        if m["event"] == event:
            return got
    raise AssertionError(f"no {event} event")


def _start_msg(call_sid: str, rate: str = "8000") -> str:
    return json.dumps({"event": "start", "sequence_number": "1", "stream_sid": "s1", "start": {
        "stream_sid": "s1", "call_sid": call_sid, "account_sid": "astra1", "from": "09000000002", "to": "09513886363",
        "custom_parameters": {}, "media_format": {"encoding": "audio/x-raw", "sample_rate": rate, "bit_rate": "16"}}})


def test_a_valid_token_for_an_unknown_call_opens_nothing(exotel_env):
    """A token for a call that does not exist must not fall through to starting a new inbound call."""
    q = f"call_id=no-such-call&t={telephony.call_token('no-such-call')}"
    with TestClient(main.app) as c:
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect(f"/api/telephony/exotel/stream?{q}") as ws:
                ws.send_text(_start_msg("exo-ghost"))
                ws.receive_text()
    with SessionLocal() as db:
        assert db.query(Call).filter(Call.channel_ref == "exo-ghost").count() == 0


def test_the_webhook_key_cannot_take_over_another_kind_of_call(exotel_env, monkeypatch):
    """The shared key finds calls by Exotel SID, but only live outbound Exotel calls: never a Twilio or inbound one."""
    from server.db import Customer
    with SessionLocal() as db:
        cust = db.query(Customer).first()
        other = main.new_call(db, cust, "twilio", "tester", "en", "kyc")
        other.channel_ref = "exo-taken"
        db.commit()
        other_id = other.id

    async def fake_tts(text, lang, rate, pace):
        return _quiet(100, rate)

    monkeypatch.setattr(main, "_exotel_tts", fake_tts)
    with TestClient(main.app) as c, c.websocket_connect("/api/telephony/exotel/stream?key=hook-secret") as ws:
        ws.send_text(_start_msg("exo-taken"))
        _until(ws, "mark")
        ws.send_text(json.dumps({"event": "stop", "stop": {"reason": "callended"}}))
    with SessionLocal() as db:
        assert not db.get(Call, other_id).state.get("ended")      # the Twilio call was not touched
        rows = db.query(Call).filter(Call.channel_ref == "exo-taken").all()
        assert {r.channel for r in rows} == {"twilio", "exotel"}   # a separate inbound call was started instead


def test_an_unknown_sample_rate_falls_back_to_8000():
    import asyncio

    class FakeWs:
        async def close(self, code=1000):
            pass

    async def none(*a):
        return b""

    hooks = xs.Hooks(begin=lambda info: None, turn=lambda *a: None, end=lambda *a: None, stt=none, tts=none)
    for asked, used in (("999999999", 8000), ("16000", 16000), ("abc", 8000)):
        s = xs.Session(FakeWs(), hooks, {})
        asyncio.run(s.on_start(json.loads(_start_msg("exo-rate", asked))))
        assert s.rate == used


def test_a_caller_rings_in_and_talks_to_astra(exotel_env, monkeypatch):
    monkeypatch.setattr(xs, "END_SILENCE_MS", 500)
    heard = []

    async def fake_stt(wav: bytes, lang):
        heard.append((len(wav), lang))
        return "English"

    async def fake_tts(text: str, lang: str, rate: int, pace: float) -> bytes:
        return _quiet(300, rate)

    monkeypatch.setattr(main, "_exotel_stt", fake_stt)
    monkeypatch.setattr(main, "_exotel_tts", fake_tts)
    with TestClient(main.app) as c, c.websocket_connect("/api/telephony/exotel/stream?key=hook-secret") as ws:
        ws.send_text(json.dumps({"event": "connected"}))
        ws.send_text(json.dumps({"event": "start", "sequence_number": "1", "stream_sid": "s1", "start": {
            "stream_sid": "s1", "call_sid": "exo-in-1", "account_sid": "astra1", "from": "09000000001",
            "to": "09513886363", "custom_parameters": {},
            "media_format": {"encoding": "audio/x-raw", "sample_rate": "8000", "bit_rate": "16"}}}))
        greeting = _until(ws, "mark")
        assert any(m["event"] == "media" for m in greeting)
        assert all(len(base64.b64decode(m["media"]["payload"])) % 320 == 0 for m in greeting if m["event"] == "media")
        ws.send_text(json.dumps({"event": "mark", "stream_sid": "s1", "mark": {"name": greeting[-1]["mark"]["name"]}}))
        for chunk in _chunks(_quiet(300) + _tone(700) + _quiet(900)):
            ws.send_text(_media(chunk))
        answer = _until(ws, "mark")             # Astra answered the caller
        assert any(m["event"] == "media" for m in answer)
        ws.send_text(json.dumps({"event": "stop", "sequence_number": "9", "stream_sid": "s1",
                                 "stop": {"call_sid": "exo-in-1", "account_sid": "astra1", "reason": "callended"}}))
    assert heard and heard[0][1] is None        # while choosing a language, speech-to-text detects it
    with SessionLocal() as db:
        call = db.query(Call).filter(Call.channel_ref == "exo-in-1").one()
        assert call.channel == "exotel" and call.started_by == "inbound"
        assert any(t.speaker == "customer" and t.text == "English" for t in call.turns)
        assert call.state["ended"]               # the hang-up closed the record
