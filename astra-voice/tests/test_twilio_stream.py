"""Twilio calls over live two-way audio (Media Streams), the same engine as Exotel calls: the caller can talk over
Astra at any moment, and Sarvam hears and speaks the Indian languages. Twilio and Sarvam are faked."""

import asyncio
import base64
import json
import time
import xml.etree.ElementTree as ET

import httpx
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from server import exotel_stream as xs
from server import main, telephony
from tests.test_exotel_breakit import FakeWS, Fake, chunks, greeted, quiet, tone, until

H = {"X-Astra": "1"}
ME = {"name": "Kavya Shetty", "phone": "+91 90000 00002", "dob": "1990-01-15", "pan": "4821",
      "address": "7 Temple Road, Mysuru"}   # made-up details


def twilio_start(call_id, token, sid="MZ1"):
    return {"event": "start", "sequenceNumber": "1", "streamSid": sid,
            "start": {"streamSid": sid, "accountSid": "ACx", "callSid": "CA" + "1" * 32, "tracks": ["inbound"],
                      "customParameters": {"call_id": call_id, "t": token},
                      "mediaFormat": {"encoding": "audio/x-mulaw", "sampleRate": 8000, "channels": 1}}}


# ------------------------------------------------------------------ the engine speaks Twilio's dialect
def test_session_uses_twilio_field_names_and_mulaw():
    fake = Fake(first="ನಮಸ್ಕಾರ, ನಾನು ಆಸ್ಟ್ರಾ.")

    async def go():
        ws = FakeWS()
        s = xs.Session(ws, fake.hooks(), {}, dialect="twilio")
        task = asyncio.create_task(s.run())
        start = twilio_start("call-1", "t")
        ws.push(start)
        await greeted(ws)
        ws.push({"event": "stop", "streamSid": "MZ1", "stop": {"accountSid": "ACx", "callSid": "CA1"}})
        await asyncio.wait_for(task, 5)
        return ws, s

    ws, s = asyncio.run(go())
    assert s.ulaw and s.rate == 8000
    sent = [m for m in ws.sent if m["event"] in ("media", "mark")]
    assert sent and all(m.get("streamSid") == "MZ1" and "stream_sid" not in m for m in sent)
    assert fake.begins[0]["custom"] == {"call_id": "call-1", "t": "t"} and fake.begins[0]["dialect"] == "twilio"
    assert fake.tts_calls[0][2] == 8000            # Sarvam is asked for phone-rate audio
    assert fake.ends == ["stopped"]


def test_caller_talks_over_astra_on_a_twilio_call():
    fake = Fake(first="ನಮಸ್ಕಾರ. " * 30, tts_ms=6000)   # a long greeting: plenty of time to interrupt

    async def go():
        ws = FakeWS(auto_mark=False)
        s = xs.Session(ws, fake.hooks(), {}, dialect="twilio")
        task = asyncio.create_task(s.run())
        ws.push(twilio_start("call-1", "t"))
        await until(lambda: ws.events("media"))
        for c in chunks(tone(900)):                    # the caller starts talking over her
            ws.push({"event": "media", "streamSid": "MZ1",
                     "media": {"payload": base64.b64encode(xs.pcm_to_ulaw(c)).decode()}})
        await until(lambda: ws.events("clear"))
        for c in chunks(quiet(1200)):
            ws.push({"event": "media", "streamSid": "MZ1",
                     "media": {"payload": base64.b64encode(xs.pcm_to_ulaw(c)).decode()}})
        await until(lambda: fake.turns)
        ws.push({"event": "stop", "streamSid": "MZ1", "stop": {}})
        await asyncio.wait_for(task, 5)
        return ws

    ws = asyncio.run(go())
    assert ws.events("clear")[0] == {"event": "clear", "streamSid": "MZ1"}   # Twilio drops the rest of her line
    assert fake.turns and fake.turns[0][1] is False                        # and what they said is a real turn


# ------------------------------------------------------------------ the real app
@pytest.fixture
def twilio_live(monkeypatch):
    for k, v in {"TELEPHONY_PROVIDER": "twilio", "TWILIO_ACCOUNT_SID": "AC" + "a" * 32, "TWILIO_AUTH_TOKEN": "b" * 32,
                 "TELEPHONY_FROM": "+14433161934", "PUBLIC_BASE_URL": "https://voice.example.in",
                 "SARVAM_API_KEY": "sk-sim"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("TWILIO_LIVE_AUDIO", raising=False)
    monkeypatch.setattr(xs, "END_SILENCE_MS", 500)
    xs._ACTIVE.clear()
    said, heard = [], []

    async def tts(text, lang, rate, pace):
        said.append((lang, text))
        return quiet(100, rate)

    async def stt(wav, lang):
        heard.append(lang)
        return "ಹೌದು"   # "yes" in Kannada

    monkeypatch.setattr(main, "_exotel_tts", tts)
    monkeypatch.setattr(main, "_exotel_stt", stt)
    placed = []
    monkeypatch.setattr(telephony.httpx, "post", lambda url, data=None, auth=None, timeout=None, **_: placed.append(data)
                        or httpx.Response(201, json={"sid": "CA" + "2" * 32}, request=httpx.Request("POST", url)))
    monkeypatch.setattr(telephony, "twilio_signature_ok", lambda *a, **k: True)
    telephony._TRIAL_CACHE.clear()
    account = {"type": "Full"}
    monkeypatch.setattr(telephony.httpx, "get", lambda url, **_: httpx.Response(200, json=account, request=httpx.Request("GET", url)))
    c = TestClient(main.app, base_url="https://testserver")
    c.__enter__()
    assert c.post("/api/auth/login", json={"username": "admin", "password": "test-admin-password"}).status_code == 200
    c.headers.update(H)
    yield c, said, heard, placed
    c.__exit__(None, None, None)


def _kannada_customer(c):
    got = [x for x in c.get("/api/customers").json() if x["name"] == ME["name"]]
    if not got:
        csv = ("name,phone,language,date_of_birth,pan_last4,address\n"
               f"{ME['name']},{ME['phone']},Kannada,{ME['dob']},{ME['pan']},\"{ME['address']}\"\n")
        assert c.post("/api/customers/upload", files={"file": ("k.csv", csv, "text/csv")}).json()["added"] == 1
        got = [x for x in c.get("/api/customers").json() if x["name"] == ME["name"]]
    return got[0]


def _answer(c, call_id):
    return c.post(f"/api/telephony/twilio/answer?call_id={call_id}&t={telephony.call_token(call_id)}", data={})


def test_answer_connects_the_call_to_the_live_stream(twilio_live):
    c, *_ = twilio_live
    cid = c.post("/api/calls", json={"customer_id": _kannada_customer(c)["id"], "channel": "phone"}).json()["call_id"]
    root = ET.fromstring(_answer(c, cid).content)
    stream = root.find("./Connect/Stream")
    assert stream is not None and stream.get("url") == "wss://voice.example.in/api/telephony/twilio/stream"
    p = {x.get("name"): x.get("value") for x in stream.findall("Parameter")}
    assert p["call_id"] == cid and telephony.check_token(cid, p["t"])


@pytest.mark.parametrize("env", [{"TWILIO_LIVE_AUDIO": "off"}, {"SARVAM_API_KEY": ""}])
def test_without_live_audio_twilio_turns_are_used(twilio_live, monkeypatch, env):
    c, *_ = twilio_live
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    cid = c.post("/api/calls", json={"customer_id": _kannada_customer(c)["id"], "channel": "phone"}).json()["call_id"]
    root = ET.fromstring(_answer(c, cid).content)
    assert root.find("./Gather") is not None and root.find("./Connect") is None


def test_a_trial_account_keeps_twilio_turns_because_it_blocks_streams(twilio_live, monkeypatch):
    """A Twilio trial replaces <Stream> with "not available on trial accounts": the caller must hear Astra instead."""
    c, *_ = twilio_live
    telephony._TRIAL_CACHE.clear()
    monkeypatch.setattr(telephony.httpx, "get", lambda url, **_: httpx.Response(200, json={"type": "Trial"},
                                                                                  request=httpx.Request("GET", url)))
    cid = c.post("/api/calls", json={"customer_id": _kannada_customer(c)["id"], "channel": "phone"}).json()["call_id"]
    root = ET.fromstring(_answer(c, cid).content)
    assert root.find("./Gather") is not None and root.find("./Connect") is None


def test_the_account_type_is_asked_once_an_hour_and_never_blocks_a_call(monkeypatch):
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC" + "c" * 32)
    telephony._TRIAL_CACHE.clear()
    asked = []

    def get(url, **_):
        asked.append(url)
        return httpx.Response(200, json={"type": "Trial"}, request=httpx.Request("GET", url))

    monkeypatch.setattr(telephony.httpx, "get", get)
    assert telephony.twilio_trial() and telephony.twilio_trial() and len(asked) == 1
    # upgraded a few minutes later: noticed without restarting the server
    sid = "AC" + "c" * 32
    telephony._TRIAL_CACHE[sid] = (telephony._TRIAL_CACHE[sid][0] - telephony.TRIAL_RECHECK_TRIAL_S - 1, True)
    monkeypatch.setattr(telephony.httpx, "get", lambda url, **_: httpx.Response(200, json={"type": "Full"},
                                                                                  request=httpx.Request("GET", url)))
    assert telephony.twilio_trial() is False

    def down(url, **_):
        raise httpx.ConnectError("no route")

    telephony._TRIAL_CACHE.clear()
    monkeypatch.setattr(telephony.httpx, "get", down)
    assert telephony.twilio_trial() is False   # Twilio unreachable: assume a full account, the call goes on
    telephony._TRIAL_CACHE.clear()


def test_kannada_call_over_the_twilio_stream_end_to_end(twilio_live):
    c, said, heard, placed = twilio_live
    cid = c.post("/api/calls", json={"customer_id": _kannada_customer(c)["id"], "channel": "phone"}).json()["call_id"]
    p = {x.get("name"): x.get("value") for x in ET.fromstring(_answer(c, cid).content).find("./Connect/Stream")}
    with c.websocket_connect("/api/telephony/twilio/stream") as ws:
        ws.send_text(json.dumps({"event": "connected", "protocol": "Call", "version": "1.0.0"}))
        ws.send_text(json.dumps(twilio_start(p["call_id"], p["t"])))
        got = json.loads(ws.receive_text())
        assert got["event"] == "media" and got["streamSid"] == "MZ1"
        for _ in range(50):                            # play out the greeting: echo marks as Twilio does
            m = json.loads(ws.receive_text())
            if m["event"] == "mark":
                ws.send_text(json.dumps({"event": "mark", "streamSid": "MZ1", "mark": m["mark"]}))
                break
        for ch in chunks(quiet(200) + tone(700) + quiet(900)):   # "ಹೌದು" (yes) to the consent question
            ws.send_text(json.dumps({"event": "media", "streamSid": "MZ1",
                                     "media": {"payload": base64.b64encode(xs.pcm_to_ulaw(ch)).decode()}}))
        t0 = time.monotonic()
        while not heard and time.monotonic() - t0 < 10:
            m = json.loads(ws.receive_text())
            if m["event"] == "mark":
                ws.send_text(json.dumps({"event": "mark", "streamSid": "MZ1", "mark": m["mark"]}))
        ws.send_text(json.dumps({"event": "stop", "streamSid": "MZ1", "stop": {}}))
    assert heard and heard[0] == "kn"                  # Sarvam was asked to hear Kannada
    assert said[0][0] == "kn"                          # and Astra spoke Kannada with Sarvam's voice
    for _ in range(50):
        rec = c.get(f"/api/calls/{cid}").json()
        if len(rec["transcript"]) >= 3:
            break
        time.sleep(0.1)
    assert any(t["speaker"] == "customer" and t["text"] == "ಹೌದು" for t in rec["transcript"])
    assert placed[0]["TimeLimit"] and int(placed[0]["TimeLimit"]) <= telephony.MAX_CALL_SECONDS


def test_a_stream_with_a_bad_token_is_refused(twilio_live):
    c, *_ = twilio_live
    cid = c.post("/api/calls", json={"customer_id": _kannada_customer(c)["id"], "channel": "phone"}).json()["call_id"]
    with c.websocket_connect("/api/telephony/twilio/stream") as ws:
        ws.send_text(json.dumps(twilio_start(cid, "forged")))
        with pytest.raises(WebSocketDisconnect) as e:
            ws.receive_text()
    assert e.value.code == 1008


def test_an_exotel_call_cannot_be_opened_as_a_twilio_stream(twilio_live, monkeypatch):
    """The token is per call, and the stream must match the call's own provider."""
    c, *_ = twilio_live
    cid = c.post("/api/calls", json={"customer_id": _kannada_customer(c)["id"], "channel": "phone"}).json()["call_id"]
    from server.db import Call, SessionLocal
    with SessionLocal() as db:
        db.get(Call, cid).channel = "exotel"
        db.commit()
    with c.websocket_connect("/api/telephony/twilio/stream") as ws:
        ws.send_text(json.dumps(twilio_start(cid, telephony.call_token(cid))))
        with pytest.raises(WebSocketDisconnect) as e:
            ws.receive_text()
    assert e.value.code == 1008


def test_a_socket_that_never_names_its_call_is_closed(monkeypatch):
    monkeypatch.setattr(xs, "START_TIMEOUT_S", 0.5)
    fake = Fake()

    async def go():
        ws = FakeWS()
        s = xs.Session(ws, fake.hooks(), {}, dialect="twilio")
        await asyncio.wait_for(s.run(), 5)
        return ws

    ws = asyncio.run(go())
    assert ws.closed == 1008 and not fake.begins


def test_fixed_lines_are_voiced_once_but_lines_with_numbers_are_never_kept(monkeypatch):
    """Astra's fixed lines come from the cache the second time (no wait for Sarvam); dates and codes are not kept."""
    import asyncio, base64
    from server import main, providers, exotel_stream
    calls = []

    async def fake_tts(text, lang, pace, sample_rate=8000):
        calls.append(text)
        return {"audio_base64": base64.b64encode(b"wav").decode()}

    monkeypatch.setattr(providers, "sarvam_tts", fake_tts)
    monkeypatch.setattr(exotel_stream, "from_wav", lambda wav, rate: b"\x00\x00" * 10)
    main._TTS_CACHE.clear()
    for _ in range(2):
        asyncio.run(main._exotel_tts("ನಮಸ್ಕಾರ, ನಾನು ಆಸ್ಟ್ರಾ.", "kn", 8000, 1.0))
        asyncio.run(main._exotel_tts("Your date of birth is 12 March 1990?", "en", 8000, 1.0))
    assert calls.count("ನಮಸ್ಕಾರ, ನಾನು ಆಸ್ಟ್ರಾ.") == 1
    assert calls.count("Your date of birth is 12 March 1990?") == 2
    main._TTS_CACHE.clear()


@pytest.mark.parametrize("live", [True, False])
def test_ring_phone_can_start_form_help_in_the_customers_language(twilio_live, monkeypatch, live):
    """Customers > 'Calls follow: Form filling help' > Ring phone: Astra rings them and helps with the form."""
    c, *_ = twilio_live
    if not live:
        monkeypatch.setenv("TWILIO_LIVE_AUDIO", "off")
    cust = _kannada_customer(c)
    r = c.post("/api/calls", json={"customer_id": cust["id"], "channel": "phone", "flow": "form"})
    assert r.status_code == 200, r.text
    cid = r.json()["call_id"]
    rec = c.get(f"/api/calls/{cid}").json()
    assert rec["flow"] == "form" and rec["transcript"][0]["lang"] == "kn"
    root = ET.fromstring(_answer(c, cid).content)
    if live:
        assert root.find("./Connect/Stream") is not None
    else:
        said = " ".join(x.text or "" for x in root.iter("Say"))
        assert "Astra" in said and root.find("./Gather") is not None


def test_form_help_calls_can_be_queued(twilio_live):
    c, *_ = twilio_live
    r = c.post("/api/calls/queue", json={"customer_ids": [_kannada_customer(c)["id"]], "flow": "form"})
    assert r.status_code == 200, r.text


# ------------------------------------------------------------------ "picks up, Astra says nothing, cut after ~5 s"
def test_the_calls_organisation_reaches_the_voice_so_its_own_sarvam_key_is_used():
    """begin runs in a worker thread and sets the call's organisation there. That used to stay in the thread: the
    voice then looked for a platform Sarvam key, found none (the key was saved on the organisation), said nothing,
    and the call was cut after the second silent try."""
    from server import settings
    fake = Fake(first="Hello.")
    seen = []

    def begin(info):
        settings.set_org("org-with-its-own-sarvam-key")
        return ("call-1", fake.first)

    async def tts(text, lang, rate, pace):
        seen.append(settings.current_org())
        return quiet(100, rate)

    async def go():
        ws = FakeWS()
        hooks = fake.hooks()
        hooks.begin, hooks.tts = begin, tts
        s = xs.Session(ws, hooks, {}, dialect="twilio")
        task = asyncio.create_task(s.run())
        ws.push(twilio_start("call-1", "t"))
        await greeted(ws)
        ws.push({"event": "stop", "streamSid": "MZ1", "stop": {}})
        await asyncio.wait_for(task, 5)

    asyncio.run(go())
    assert seen and set(seen) == {"org-with-its-own-sarvam-key"}


def test_when_the_voice_fails_a_twilio_stream_hands_over_at_once_instead_of_sitting_silent():
    fake = Fake(first="Hello.")
    fake.tts_error = RuntimeError("Sarvam 401")

    async def go():
        ws = FakeWS()
        s = xs.Session(ws, fake.hooks(), {}, dialect="twilio")
        task = asyncio.create_task(s.run())
        t0 = time.monotonic()
        ws.push(twilio_start("call-1", "t"))
        await asyncio.wait_for(task, 5)
        return time.monotonic() - t0

    took = asyncio.run(go())
    assert took < 2                                     # no silent wait for a second failure
    assert fake.ends == [xs.VOICE_FAILED]


def test_the_stream_twiml_redirects_back_to_astra_when_the_stream_closes(twilio_live):
    c, *_ = twilio_live
    cid = c.post("/api/calls", json={"customer_id": _kannada_customer(c)["id"], "channel": "phone"}).json()["call_id"]
    root = ET.fromstring(_answer(c, cid).content)
    red = root.find("./Redirect")
    assert red is not None and list(root).index(red) == len(root) - 1          # after <Connect>
    assert "/api/telephony/twilio/answer?" in red.text and "fallback=1" in red.text
    assert f"t={telephony.call_token(cid)}" in red.text


def test_a_failed_stream_carries_on_with_twilios_voice_from_the_same_question(twilio_live):
    c, *_ = twilio_live
    cid = c.post("/api/calls", json={"customer_id": _kannada_customer(c)["id"], "channel": "phone"}).json()["call_id"]
    main._exotel_end(cid, xs.VOICE_FAILED)              # the voice failed: the call must not be closed
    assert c.get(f"/api/calls/{cid}").json()["status"] == "In progress"
    r = c.post(f"/api/telephony/twilio/answer?call_id={cid}&t={telephony.call_token(cid)}&fallback=1", data={})
    root = ET.fromstring(r.content)
    assert root.find("./Gather") is not None and root.find("./Connect") is None   # never back into a failing stream
    rec = c.get(f"/api/calls/{cid}").json()
    assert rec["status"] == "In progress"


def test_after_a_normal_goodbye_the_redirect_just_hangs_up(twilio_live):
    c, *_ = twilio_live
    cid = c.post("/api/calls", json={"customer_id": _kannada_customer(c)["id"], "channel": "phone"}).json()["call_id"]
    assert c.post(f"/api/calls/{cid}/hangup").status_code == 200
    r = c.post(f"/api/telephony/twilio/answer?call_id={cid}&t={telephony.call_token(cid)}&fallback=1", data={})
    root = ET.fromstring(r.content)
    assert root.find("./Hangup") is not None and root.find("./Gather") is None
