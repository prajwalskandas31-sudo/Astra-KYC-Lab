"""End-to-end Exotel call simulation: the real app, the real API and the real stream route.

Only the outside services are faked: Exotel's REST API (we capture the request it would get and act as Exotel's
audio stream ourselves) and Sarvam (speech-to-text answers like a caller would; text-to-speech returns silence).
Each scenario prints the conversation, so `pytest -s tests/test_exotel_e2e.py` doubles as a demo transcript.
"""
import json
import queue
import re
import threading
import time
from urllib.parse import urlsplit

import httpx
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from server import exotel_stream, main, telephony
from tests.test_exotel_breakit import chunks, quiet, tone

H = {"X-Astra": "1"}
RATE = 16000                      # what Astra asks Exotel for (EXOTEL_STREAM_RATE)
ME = {"name": "Asha Rao", "phone": "+91 90000 00001", "dob": "1999-03-31", "pan": "4821",
      "address": "12 MG Road, Bengaluru"}   # made-up details for the demo customer


class FakeExotel:
    """Stands in for Exotel: records the Calls/connect request, then plays the caller over the audio stream."""

    def __init__(self, status=200, body=None):
        self.requests, self.status = [], status
        self.body = body if body is not None else {"Call": {"Sid": "exo-sim-1", "Status": "in-progress"}}

    def post(self, url, data=None, auth=None, timeout=None, **_):
        self.requests.append({"url": url, "data": dict(data or {}), "auth": bool(auth)})
        return httpx.Response(self.status, json=self.body, request=httpx.Request("POST", url))


class Line:
    """The caller's end of the stream: reads in a thread so we can tell when Astra has finished talking."""

    def __init__(self, ws):
        self.ws, self.q, self.closed = ws, queue.Queue(), None
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        try:
            while True:
                self.q.put(json.loads(self.ws.receive_text()))
        except WebSocketDisconnect as e:
            self.closed = e.code or 1000
        except Exception:
            self.closed = self.closed or -1
        self.q.put(None)

    def wait_until_astra_stops(self, quiet_for=0.8, limit=20.0) -> bool:
        """Echo marks (as Exotel does once audio has played) until Astra goes quiet. False = the call closed."""
        heard, t0 = False, time.monotonic()
        while time.monotonic() - t0 < limit:
            try:
                m = self.q.get(timeout=quiet_for)
            except queue.Empty:
                if heard:
                    return True
                continue
            if m is None:
                return False
            if m["event"] == "mark":
                heard = True
                self.ws.send_text(json.dumps({"event": "mark", "stream_sid": "s1", "mark": m["mark"]}))
        raise AssertionError("Astra never finished speaking")

    def say(self):
        """The caller speaks (a tone stands in for the voice; fake speech-to-text supplies the words)."""
        import base64
        for c in chunks(quiet(200, RATE) + tone(700, rate=RATE) + quiet(1200, RATE), rate=RATE):
            self.ws.send_text(json.dumps({"event": "media", "stream_sid": "s1",
                                          "media": {"payload": base64.b64encode(c).decode()}}))


@pytest.fixture
def sim(monkeypatch):
    for k, v in {"TELEPHONY_PROVIDER": "exotel", "EXOTEL_SID": "astraconsultants1", "EXOTEL_API_KEY": "k",
                 "EXOTEL_API_TOKEN": "t", "EXOTEL_SUBDOMAIN": "api.exotel.com", "TELEPHONY_FROM": "+919513886363",
                 "PUBLIC_BASE_URL": "https://voice.astraconsultants.in", "SARVAM_API_KEY": "sk-sim"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("EXOTEL_FLOW_URL", raising=False)
    monkeypatch.setattr(exotel_stream, "END_SILENCE_MS", 500)
    exotel_stream._ACTIVE.clear()
    said, heard, asked = [], [], []

    async def tts(text, lang, rate, pace):
        said.append(text)
        return quiet(100, rate)

    answers = {"next": None}

    async def stt(wav, lang):
        import asyncio
        last = (said[-1] if said else "").lower()   # the piece of speech Astra just finished with
        asked.append(last)
        a = await asyncio.to_thread(answers["next"], last) if answers["next"] else "yes"
        heard.append(a)
        return a

    monkeypatch.setattr(main, "_exotel_tts", tts)
    monkeypatch.setattr(main, "_exotel_stt", stt)
    c = TestClient(main.app, base_url="https://testserver")   # https: the login cookie is marked secure
    c.__enter__()
    assert c.post("/api/auth/login", json={"username": "admin", "password": "test-admin-password"}).status_code == 200
    c.headers.update(H)
    yield c, said, heard, answers
    c.__exit__(None, None, None)


def _add_me(c) -> dict:
    got = c.get("/api/customers")
    assert isinstance(got.json(), list), (got.status_code, got.text[:300])
    existing = [x for x in got.json() if x["name"] == ME["name"]]
    if not existing:
        csv = ("name,phone,language,date_of_birth,pan_last4,address\n"
               f"{ME['name']},{ME['phone']},English,{ME['dob']},{ME['pan']},\"{ME['address']}\"\n")
        r = c.post("/api/customers/upload", files={"file": ("me.csv", csv, "text/csv")}).json()
        assert r["added"] == 1, r
    return next(x for x in c.get("/api/customers").json() if x["name"] == ME["name"])


def _caller(c, cid):
    y, mo, d = ME["dob"].split("-")

    def answer(astra: str) -> str:
        if "date of birth" in astra:
            return f"{int(d)} {mo} {y}"
        if "helping you" in astra:
            return "no"
        if "code" in astra and ("say" in astra or "read" in astra) and "digit" in astra:
            msgs = c.get(f"/api/calls/{cid}/sms").json()
            return " ".join(msgs[-1]["body"][:4]) if msgs else "I did not get it"
        return "yes"
    return answer


def _converse(c, path, start, said, heard, turns=20):
    with c.websocket_connect(path) as ws:
        ws.send_text(json.dumps({"event": "connected"}))
        ws.send_text(json.dumps(start))
        line = Line(ws)
        for _ in range(turns):
            if not line.wait_until_astra_stops():
                break
            line.say()
        else:
            raise AssertionError("call never finished")
        for _ in range(50):
            if line.closed is not None:
                break
            time.sleep(0.1)
        return line.closed


def _start(call_sid, frm):
    return {"event": "start", "stream_sid": "s1", "start": {
        "stream_sid": "s1", "call_sid": call_sid, "account_sid": "astraconsultants1", "from": frm,
        "to": "09513886363", "custom_parameters": {},
        "media_format": {"encoding": "audio/x-raw", "sample_rate": str(RATE), "bit_rate": "16"}}}


def _show(title, said, heard, rec):
    print(f"\n===== {title} =====")
    print("  caller heard as:", heard)
    for t in rec.get("transcript", []):
        print(f"  {t['speaker']:>8}: {t['text'][:140]}")
    print(f"  -> status: {rec.get('status')}, verification: {(rec.get('verification') or {}).get('result')}")


def test_outbound_kyc_call_end_to_end(sim, monkeypatch):
    c, said, heard, answers = sim
    exo = FakeExotel()
    monkeypatch.setattr(telephony.httpx, "post", exo.post)
    me = _add_me(c)

    # 1. staff press "Call by phone": Astra asks Exotel to ring the customer and stream the audio back
    r = c.post("/api/calls", json={"customer_id": me["id"], "channel": "phone"})
    assert r.status_code == 200, r.text
    cid = r.json()["call_id"]
    req = exo.requests[-1]
    assert req["url"] == "https://api.exotel.com/v1/Accounts/astraconsultants1/Calls/connect.json" and req["auth"]
    d = req["data"]
    assert d["From"] == "+919000000001" and d["CallerId"] == "09513886363" and d["CustomField"] == cid
    assert d["StreamType"] == "bidirectional" and int(d["TimeLimit"]) <= 14400
    stream = urlsplit(d["StreamUrl"])
    assert stream.scheme == "wss" and stream.netloc == "voice.astraconsultants.in"

    # 2. the customer answers: Exotel opens the stream and the whole KYC conversation runs over it
    answers["next"] = _caller(c, cid)
    code = _converse(c, f"{stream.path}?{stream.query}", _start("exo-sim-1", "09000000001"), said, heard)
    assert code == 1000, f"stream closed with {code}"

    rec = c.get(f"/api/calls/{cid}").json()
    _show("Outbound KYC call over Exotel", said, heard, rec)
    assert rec["status"] == "Completed", rec["status"]
    assert rec["consent"]["given"]
    assert rec["audit"]["integrity"].startswith("intact")
    assert said[0].startswith("Hello Asha Rao") and len(heard) >= 3
    assert not exotel_stream._ACTIVE                       # the stream let go of the call


def test_customer_rings_astra_and_hangs_up_midway(sim, monkeypatch):
    c, said, heard, answers = sim
    me = _add_me(c)
    answers["next"] = lambda astra: "English"   # the greeting asks for a language in several languages
    with c.websocket_connect(f"/api/telephony/exotel/stream?key=hook-secret&sample-rate={RATE}") as ws:
        ws.send_text(json.dumps(_start("exo-sim-in-1", "09000000001")))
        line = Line(ws)
        assert line.wait_until_astra_stops()
        line.say()
        assert line.wait_until_astra_stops()
        ws.send_text(json.dumps({"event": "stop", "stream_sid": "s1", "stop": {"reason": "callended"}}))
    from server.db import Call, SessionLocal
    with SessionLocal() as db:
        call = db.query(Call).filter(Call.customer_id == me["id"], Call.started_by == "inbound") \
            .order_by(Call.started_at.desc()).first()
        assert call, "inbound call not recorded against the customer"
        assert call.channel == "exotel" and call.channel_ref == "exo-sim-in-1"
        cid = call.id
    for _ in range(50):   # the stream closes the record just after the socket goes
        rec = c.get(f"/api/calls/{cid}").json()
        if rec["status"] != "In progress":
            break
        time.sleep(0.1)
    _show("Customer calls the Exotel number, hangs up", said, heard, rec)
    assert rec["status"] != "In progress"                  # the record was closed when the caller hung up
    assert not exotel_stream._ACTIVE


def test_exotel_refusing_the_call_is_reported_clearly(sim, monkeypatch):
    c, *_ = sim
    exo = FakeExotel(401, {"RestException": {"Message": "Authentication failed"}})
    monkeypatch.setattr(telephony.httpx, "post", exo.post)
    me = _add_me(c)
    r = c.post("/api/calls", json={"customer_id": me["id"], "channel": "phone"})
    print("\n===== Exotel refuses (wrong key) =====\n ", r.status_code, r.text[:200])
    assert r.status_code >= 400 and "exotel" in r.text.lower()
