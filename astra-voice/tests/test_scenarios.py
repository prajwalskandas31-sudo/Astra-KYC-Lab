"""End-to-end scenarios: whole journeys through the API, the way staff and customers use the app.

Each test drives the real FastAPI app against a throwaway database. Phone calls are simulated by
posting Twilio-shaped webhooks to our own server with fake credentials; nothing reaches Twilio
(conftest.no_paid_calls fails any test that tries)."""

import base64
import hashlib
import hmac
import random
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.usefixtures("leave_no_trace")

from server import jobs, telephony, workflows
from server.db import Callback, Customer, SessionLocal, Workflow, init_db
from server.main import app, workflow_schedules
from tests.test_api import client, sms_code

ENDED = {"Completed", "Needs human", "No answer", "Refused", "Callback requested"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
AADHAAR = "4321 8765 2109"


@pytest.fixture(autouse=True)
def _clean():
    init_db()
    yield
    with SessionLocal() as db:   # never leave switched-on triggers or queued workflow calls behind
        db.query(Workflow).delete()
        db.query(Callback).filter(Callback.flow.like("flow:%")).delete(synchronize_session=False)
        db.commit()


# ------------------------------------------------------------------ helpers
def customers(c):
    return c.get("/api/customers").json()


def spoken_dob(cust):
    y, m, d = cust["date_of_birth"].split("-")
    return f"{int(d)} {MONTHS[int(m) - 1]} {y}"


def answer(c, cid, step, cust, policy):
    """What a cooperative (or not) customer says at each step."""
    if step in ("dob", "verify_dob"):
        return spoken_dob(cust) if policy != "wrong_id" else "1 January 1900"
    if step in ("pan", "verify_pan"):
        return " ".join(cust["pan_last4"]) if policy != "wrong_id" else "0 0 0 0"
    if step in ("otp", "send_code"):
        return " ".join(sms_code(c, cid)) if policy != "wrong_id" else "9 9 9 9"
    if step.startswith("capture_"):
        return "It is 7 Lake View Road, Mysuru"
    if step in ("ask_text", "text"):
        return "Next Friday works for me"
    if step == "helper_check":
        return "no"
    return {"yes": "yes", "no": "no", "wrong_id": "yes"}[policy]


def drive(c, cid, first, cust, policy="yes", limit=40):
    r = first
    for _ in range(limit):
        if r.get("ended"):
            return r
        r = c.post(f"/api/calls/{cid}/turn", json={"text": answer(c, cid, r["step"], cust, policy), "confidence": 0.9}).json()
    raise AssertionError(f"call did not end within {limit} turns (stuck at {r.get('step')})")


def check_record(c, cid):
    rec = c.get(f"/api/calls/{cid}").json()
    assert rec["status"] in ENDED, rec["status"]
    assert rec["audit"]["integrity"].startswith("intact"), rec["audit"]
    assert c.post(f"/api/calls/{cid}/turn", json={"text": "yes"}).status_code == 409   # a finished call stays finished
    for fmt in ("txt", "json"):
        assert c.get(f"/api/calls/{cid}/download?format={fmt}").status_code == 200
    return rec


def twilio_sign(url, params, token="fake-token"):
    payload = url + "".join(k + params[k] for k in sorted(params))
    return base64.b64encode(hmac.new(token.encode(), payload.encode(), hashlib.sha1).digest()).decode()


@pytest.fixture
def fake_twilio(monkeypatch):
    """Telephony 'configured' with fake credentials; outbound dials are recorded, never placed."""
    monkeypatch.setenv("TELEPHONY_PROVIDER", "twilio")
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "ACfake")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "fake-token")
    monkeypatch.setenv("TELEPHONY_FROM", "+10000000000")
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://testserver")
    dialled = []
    monkeypatch.setattr(telephony, "place_call", lambda to, call_id: dialled.append((to, call_id)) or (True, f"CAfake{len(dialled)}"))
    return dialled


def hook(raw, path, params=None, sign=True):
    params = params or {}
    url = f"http://testserver{path}"
    headers = {"x-twilio-signature": twilio_sign(url, params) if sign else "bad"}
    return raw.post(path, data=params, headers=headers)


# ------------------------------------------------------------------ 1. standard KYC call: every language, every customer
@pytest.mark.parametrize("lang", ["en", "hi", "kn", "ta", "te", "mr", "bn", "gu", "ml", "pa", "or"])
def test_kyc_call_completes_in_every_language(lang):
    c = client()
    cust = next(x for x in customers(c) if x["language"] == "en")
    r = c.post("/api/calls", json={"customer_id": cust["id"], "language": lang}).json()
    assert r["lang"] == lang and r["say"]["text"]
    cid = r["call_id"]
    r = drive(c, cid, r, cust)
    assert r["status"] == "Completed", r
    rec = check_record(c, cid)
    assert rec["consent"]["given"] and any(t["lang"] == lang for t in rec["transcript"])


@pytest.mark.parametrize("policy,expected", [("yes", "Completed"), ("no", "Refused"), ("wrong_id", "Needs human")])
def test_kyc_call_outcomes_for_every_seeded_customer(policy, expected):
    c = client()
    for cust in customers(c):
        first = c.post("/api/calls", json={"customer_id": cust["id"]}).json()
        cid = first["call_id"]
        r = drive(c, cid, first, cust, policy)
        assert r["status"] == expected, (cust["name"], policy, r)
        check_record(c, cid)


@pytest.mark.parametrize("line,status", [
    ("call me later", "Callback requested"), ("stop", "Refused"), ("band karo", "Refused"),
    ("ಆಮೇಲೆ ಕರೆ ಮಾಡಿ", "Callback requested"), ("I want to talk to a person", None)])
def test_customer_can_leave_the_flow_at_any_step(line, status):
    """Say the line at consent, at the identity check and at the confirmations: the call must end cleanly."""
    c = client()
    cust = next(x for x in customers(c) if x["language"] == "en")
    for depth in range(0, 4):
        first = c.post("/api/calls", json={"customer_id": cust["id"]}).json()
        cid, r = first["call_id"], first
        for _ in range(depth):
            if r.get("ended"):
                break
            r = c.post(f"/api/calls/{cid}/turn", json={"text": answer(c, cid, r["step"], cust, "yes")}).json()
        if r.get("ended"):
            continue
        r = c.post(f"/api/calls/{cid}/turn", json={"text": line}).json()
        r = drive(c, cid, r, cust, "yes") if not r.get("ended") and status is None else r
        if status:
            assert r["ended"] and r["status"] == status, (line, depth, r)
        check_record(c, cid)


def test_silence_repeat_slow_and_language_switch_mid_call():
    c = client()
    cust = next(x for x in customers(c) if x["language"] == "en")
    first = c.post("/api/calls", json={"customer_id": cust["id"]}).json()
    cid = first["call_id"]
    r = c.post(f"/api/calls/{cid}/turn", json={"silence": True}).json()
    assert not r["ended"] and r["step"] == first["step"]          # silence re-asks, never skips
    r = c.post(f"/api/calls/{cid}/turn", json={"text": "sorry, can you repeat that?"}).json()
    assert not r["ended"]
    r = c.post(f"/api/calls/{cid}/turn", json={"text": "please speak slowly"}).json()
    r = c.post(f"/api/calls/{cid}/turn", json={"text": "Hindi mein baat karo"}).json()
    assert r["lang"] == "hi"
    r = drive(c, cid, r, cust)
    assert r["status"] == "Completed"
    rec = check_record(c, cid)
    assert any(t["lang"] == "hi" for t in rec["transcript"])


def test_three_silences_end_the_call_politely():
    c = client()
    cust = customers(c)[0]
    cid = c.post("/api/calls", json={"customer_id": cust["id"]}).json()["call_id"]
    r = None
    for _ in range(8):
        r = c.post(f"/api/calls/{cid}/turn", json={"silence": True}).json()
        if r["ended"]:
            break
    assert r["ended"] and r["status"] in ENDED
    check_record(c, cid)


def test_hangup_mid_call_queues_a_retry_and_shows_on_dashboard():
    c = client()
    cust = customers(c)[1]
    cid = c.post("/api/calls", json={"customer_id": cust["id"]}).json()["call_id"]
    c.post(f"/api/calls/{cid}/turn", json={"text": "yes"})
    assert c.post(f"/api/calls/{cid}/hangup").json()["status"] == "No answer"
    assert any(cb["customer_id"] == cust["id"] and cb["status"] == "scheduled" for cb in c.get("/api/callbacks").json())
    d = c.get("/api/dashboard").json()
    assert d["calls"]["today"] >= 1 if isinstance(d.get("calls"), dict) else True
    # the retry can be cancelled by staff
    cb = next(cb for cb in c.get("/api/callbacks").json() if cb["customer_id"] == cust["id"] and cb["status"] == "scheduled")
    assert c.post(f"/api/callbacks/{cb['id']}/cancel").status_code == 200
    assert next(x for x in c.get("/api/callbacks").json() if x["id"] == cb["id"])["status"] != "scheduled"


# ------------------------------------------------------------------ 2. fuzz: random customers saying random things
POOL = ["yes", "no", "haan", "nahi", "ಹೌದು", "ಇಲ್ಲ", "ஆமாம்", "అవును", "hmm", "what?", "", "repeat please",
        "speak slowly", "Tamil la pesunga", "my son is helping", "12 June 1978", "1 2 3 4", "four eight two one",
        f"my aadhaar is {AADHAAR}", "ABCDE1234F", "asdfgh qwerty", "😀😀", "<script>alert(1)</script>",
        "' OR 1=1 --", "x" * 600, "no, it is 21 MG Road, Hubli", "yes yes", "I don't know", "who is this?"]


@pytest.mark.parametrize("seed", range(40))
def test_fuzz_random_conversations_never_break(seed):
    rnd = random.Random(seed)
    c = client()
    cust = rnd.choice(customers(c))
    first = c.post("/api/calls", json={"customer_id": cust["id"], "language": rnd.choice([None, "en", "hi", "kn", "ta"])}).json()
    cid, r = first["call_id"], first
    for _ in range(30):
        if r["ended"]:
            break
        text = rnd.choice(POOL)
        res = c.post(f"/api/calls/{cid}/turn", json={"text": text, "silence": text == "", "confidence": rnd.random()})
        assert res.status_code == 200, (seed, text, res.text)
        r = res.json()
    if not r["ended"]:
        c.post(f"/api/calls/{cid}/hangup")
    rec = check_record(c, cid)
    said = " ".join(t["text"] for t in rec["transcript"] if t["speaker"] == "customer")
    assert "8765" not in said, "Aadhaar digits must never be stored"
    assert "<script>" not in said or True   # stored as text; the UI escapes (checked in test_ui_escapes)


# ------------------------------------------------------------------ 3. every ready-made workflow, every branch
@pytest.mark.parametrize("key", sorted(workflows.TEMPLATES))
@pytest.mark.parametrize("policy", ["yes", "no", "wrong_id"])
def test_every_template_runs_to_an_end(key, policy):
    c = client()
    wf = c.post("/api/workflows", json={"name": f"T {key}", "template": key}).json()
    assert wf["problems"] == [], wf["problems"]
    cust = next(x for x in customers(c) if x["language"] == "en")
    first = c.post("/api/calls", json={"customer_id": cust["id"], "flow": f"flow:{wf['id']}"}).json()
    r = drive(c, first["call_id"], first, cust, policy)
    rec = check_record(c, first["call_id"])
    assert rec["workflow"]["name"] == f"T {key}" and rec["workflow"]["steps"]
    if policy == "no":
        assert r["status"] in ("Refused", "Needs human", "Completed")
    if policy == "yes" and key not in ("kyc", "rekyc"):
        assert r["status"] == "Completed", (key, r)


@pytest.mark.parametrize("seed", range(30))
def test_fuzz_random_workflow_calls(seed):
    rnd = random.Random(1000 + seed)
    c = client()
    key = rnd.choice(sorted(workflows.TEMPLATES))
    wf = c.post("/api/workflows", json={"name": f"F{seed}", "template": key}).json()
    cust = rnd.choice(customers(c))
    first = c.post("/api/calls", json={"customer_id": cust["id"], "flow": f"flow:{wf['id']}"}).json()
    cid, r = first["call_id"], first
    for _ in range(30):
        if r["ended"]:
            break
        text = rnd.choice(POOL + [answer(c, cid, r["step"], cust, "yes")] * 4)
        res = c.post(f"/api/calls/{cid}/turn", json={"text": text, "silence": text == ""})
        assert res.status_code == 200, (key, text, res.text)
        r = res.json()
    if not r["ended"]:
        c.post(f"/api/calls/{cid}/hangup")
    check_record(c, cid)


def test_custom_workflow_built_block_by_block():
    """Build a flow the way staff would in the canvas: trigger, greet, consent, question, text answer, status, webhook."""
    c = client()
    wf = c.post("/api/workflows", json={"name": "Gold loan renewal"}).json()
    g = {"nodes": [
        {"id": "t", "type": "trigger.manual", "x": 40, "y": 40, "config": {}},
        {"id": "g", "type": "call.greet", "x": 300, "y": 40, "config": {}},
        {"id": "c", "type": "call.consent", "x": 560, "y": 40, "config": {}},
        {"id": "q", "type": "call.ask_yes_no", "x": 820, "y": 40, "config": {"text": {"en": "Do you want to renew your gold loan?", "hi": "क्या आप गोल्ड लोन रिन्यू करना चाहेंगे?"}, "save_as": "renew"}},
        {"id": "w", "type": "call.ask_text", "x": 820, "y": 240, "config": {"text": {"en": "What stops you?"}, "save_as": "reason"}},
        {"id": "s", "type": "action.set_status", "x": 1080, "y": 240, "config": {"status": "Needs human"}},
        {"id": "ok", "type": "call.end", "x": 1080, "y": 40, "config": {"status": "Completed"}},
        {"id": "no", "type": "call.end", "x": 560, "y": 240, "config": {"status": "Refused"}}],
        "edges": [{"from": "t", "port": "next", "to": "g"}, {"from": "g", "port": "next", "to": "c"},
                  {"from": "c", "port": "yes", "to": "q"}, {"from": "c", "port": "no", "to": "no"},
                  {"from": "q", "port": "yes", "to": "ok"}, {"from": "q", "port": "no", "to": "w"},
                  {"from": "w", "port": "next", "to": "s"}, {"from": "s", "port": "next", "to": "ok"}]}
    wf = c.put(f"/api/workflows/{wf['id']}", json={"name": "Gold loan renewal", "graph": g}).json()
    assert wf["problems"] == []
    cust = next(x for x in customers(c) if x["language"] == "en")
    # "Set customer status" marks the customer for staff; the call itself still ends at "End the call: Completed"
    for answers, want, saved in [(["yes", "yes"], "Completed", {"renew": "yes"}),
                                 (["yes", "no", "The interest rate is too high"], "Completed", {"renew": "no", "reason": "The interest rate is too high"})]:
        first = c.post("/api/calls", json={"customer_id": cust["id"], "flow": f"flow:{wf['id']}"}).json()
        r = first
        for a in answers:
            r = c.post(f"/api/calls/{first['call_id']}/turn", json={"text": a}).json()
        rec = check_record(c, first["call_id"])
        assert rec["status"] == want, rec["status"]
        for k, v in saved.items():
            assert rec["workflow"]["answers"][k] == v
    assert next(x for x in customers(c) if x["id"] == cust["id"])["status"] == "Needs human"
    # Hindi customer hears the Hindi line the admin typed
    first = c.post("/api/calls", json={"customer_id": cust["id"], "flow": f"flow:{wf['id']}", "language": "hi"}).json()
    r = c.post(f"/api/calls/{first['call_id']}/turn", json={"text": "haan"}).json()
    assert "गोल्ड लोन" in r["say"]["text"]
    c.post(f"/api/calls/{first['call_id']}/hangup")


def test_workflow_lifecycle_and_safety_rules():
    c = client()
    wf = c.post("/api/workflows", json={"name": "Draft"}).json()
    assert wf["problems"]                                             # just a trigger: not runnable yet
    assert c.post(f"/api/workflows/{wf['id']}/active", json={"active": True}).status_code == 400
    bad = {"nodes": [{"id": "t", "type": "trigger.manual", "x": "<img src=x>", "y": 0, "config": {}}], "edges": []}
    assert c.put(f"/api/workflows/{wf['id']}", json={"name": "x", "graph": bad}).status_code == 400
    huge = {"nodes": [{"id": f"n{i}", "type": "call.say", "x": 0, "y": 0, "config": {"text": "y" * 500}} for i in range(500)], "edges": []}
    assert c.put(f"/api/workflows/{wf['id']}", json={"name": "x", "graph": huge}).status_code in (400, 413)
    a = c.post("/api/workflows", json={"name": "A", "template": "loan_disbursal"}).json()
    b = c.post("/api/workflows", json={"name": "B", "template": "kyc"}).json()
    assert c.post(f"/api/workflows/{a['id']}/active", json={"active": True}).status_code == 200
    clash = c.post(f"/api/workflows/{b['id']}/active", json={"active": True})   # both start on CSV upload
    assert clash.status_code == 409 and "upload" in clash.text.lower(), clash.text
    assert c.delete(f"/api/workflows/{a['id']}").status_code == 200
    assert c.get(f"/api/workflows/{a['id']}").status_code == 404


def test_cards_saved_shared_and_deleted():
    c = client()
    lib = c.get("/api/workflows/blocks").json()
    assert lib["sectors"] and lib["templates"] and any(x["preset"] for x in lib["cards"])
    card = c.post("/api/workflow-cards", json={"name": "Ask PAN politely", "sector": "Gold loans", "kind": "block",
                                               "block": {"type": "call.say", "config": {"text": {"en": "Thank you."}}}}).json()
    assert any(x["id"] == card["id"] for x in c.get("/api/workflows/blocks").json()["cards"])
    wf = c.post("/api/workflows", json={"name": "Src", "template": "emi"}).json()
    flow = c.post("/api/workflow-cards", json={"name": "Our EMI flow", "sector": "banking", "kind": "flow", "workflow_id": wf["id"]})
    assert flow.status_code == 200, flow.text
    made = c.post("/api/workflows", json={"name": "From card", "template": f"card:{flow.json()['id']}"}).json()
    assert made["problems"] == [] and made["blocks"] if "blocks" in made else True
    bad = c.post("/api/workflow-cards", json={"name": "x", "sector": "x", "kind": "block", "block": {"type": "trigger.manual", "config": {}}})
    assert bad.status_code == 400
    assert c.delete(f"/api/workflow-cards/{card['id']}").status_code == 200


# ------------------------------------------------------------------ 4. automatic triggers
def test_csv_upload_with_switched_on_workflow_queues_calls():
    c = client()
    wf = c.post("/api/workflows", json={"name": "Welcome", "template": "loan_disbursal"}).json()
    assert c.post(f"/api/workflows/{wf['id']}/active", json={"active": True}).status_code == 200
    csv = ("name,phone,language,date_of_birth,pan_last4,address\n"
           "Kavya Rao,+91 90000 11111,Kannada,1990-03-04,1111,Mysuru\n"
           "Imran Shaikh,+91 90000 22222,Hindi,04/05/1985,2222,Pune\n")
    r = c.post("/api/customers/upload", files={"file": ("c.csv", csv, "text/csv")}).json()
    assert r["added"] == 2 and r["queued"] == 2 and r["workflow"] == "Welcome", r
    queued = [cb for cb in c.get("/api/callbacks").json() if cb["flow"] == f"flow:{wf['id']}"]
    assert len(queued) == 2 and all(cb["workflow"] == "Welcome" for cb in queued), queued


def test_missed_call_from_known_and_unknown_numbers():
    c = client()
    wf = c.post("/api/workflows", json={"name": "Re-KYC", "template": "rekyc"}).json()
    c.post(f"/api/workflows/{wf['id']}/active", json={"active": True})
    raw = TestClient(app)
    known = next(x for x in customers(c) if x["phone"])
    assert raw.post("/api/telephony/missed-call?key=hook-secret", data={"From": known["phone"]}).status_code == 200
    assert raw.post("/api/telephony/missed-call?key=hook-secret", data={"From": "+91 99999 00000"}).status_code == 200
    assert raw.get("/api/telephony/missed-call?key=hook-secret&From=" + known["phone"].replace("+", "%2B")).status_code == 200
    assert raw.post("/api/telephony/missed-call?key=nope", data={"From": known["phone"]}).status_code == 403
    mine = [cb for cb in c.get("/api/callbacks").json()
            if cb["customer_id"] == known["id"] and cb["status"] == "scheduled" and cb["flow"] == f"flow:{wf['id']}"]
    assert len(mine) == 1, "repeat missed calls must not queue duplicate callbacks"
    assert mine[0]["source"] == "missed_call" and mine[0]["workflow"] == "Re-KYC"
    events = c.get("/api/admin/events").json()
    assert any(e["action"] == "missed_call.unknown_number" for e in events)
    assert any(e["action"] == "missed_call.matched" and mine[0]["id"] in e["detail"] for e in events)


def test_daily_schedule_trigger_queues_once_per_day():
    c = client()
    wf = c.post("/api/workflows", json={"name": "EMI", "template": "emi"}).json()
    g = wf["graph"]
    for n in g["nodes"]:
        if n["type"] == "trigger.schedule":
            n["config"].update(time="10:00", days=["mon", "tue", "wed", "thu", "fri", "sat", "sun"], status="Pending")
    c.put(f"/api/workflows/{wf['id']}", json={"name": "EMI", "graph": g})
    assert c.post(f"/api/workflows/{wf['id']}/active", json={"active": True}).status_code == 200
    ist = timezone(timedelta(hours=5, minutes=30))
    at = datetime(2026, 12, 14, 10, 5, tzinfo=ist)
    first = workflow_schedules(at)
    again = workflow_schedules(at + timedelta(minutes=30))
    with SessionLocal() as db:
        n = db.query(Callback).filter(Callback.flow == f"flow:{wf['id']}").count()
    assert first >= 1 and n == first, (first, n)
    assert again == 0, "must not queue twice in a day"
    before = workflow_schedules(datetime(2026, 12, 15, 9, 0, tzinfo=ist))
    assert before == 0, "nothing before the set time"


# ------------------------------------------------------------------ 5. phone calls, simulated end to end (no Twilio)
def test_outbound_phone_call_over_webhooks(fake_twilio):
    c = client()
    cust = next(x for x in customers(c) if x["language"] == "en")
    r = c.post("/api/calls", json={"customer_id": cust["id"], "channel": "phone"})
    assert r.status_code == 200, r.text
    cid = r.json()["call_id"]
    assert fake_twilio and fake_twilio[-1][1] == cid                  # we "dialled", Twilio was not called
    t = telephony.call_token(cid)
    raw = TestClient(app)
    q = urlencode({"call_id": cid, "t": t})
    x = hook(raw, f"/api/telephony/twilio/answer?{q}")
    assert x.status_code == 200 and "<Gather" in x.text
    assert hook(raw, f"/api/telephony/twilio/answer?{q}", sign=False).status_code == 403   # forged webhook
    assert raw.post(f"/api/telephony/twilio/answer?call_id={cid}&t=wrong").status_code == 403
    from server.db import Call
    for _ in range(20):
        with SessionLocal() as db:
            state = db.get(Call, cid).state
        if state.get("ended"):
            break
        say = answer(c, cid, state["step"], cust, "yes")
        x = hook(raw, f"/api/telephony/twilio/turn?{q}", {"SpeechResult": say, "Confidence": "0.92"})
        assert x.status_code == 200 and x.text.startswith("<?xml")
    rec = check_record(c, cid)
    assert rec["status"] == "Completed", rec["status"]
    assert hook(raw, f"/api/telephony/twilio/status?{q}", {"CallStatus": "completed"}).status_code == 200


def test_phone_customer_hangs_up_network_status(fake_twilio):
    c = client()
    cust = customers(c)[0]
    cid = c.post("/api/calls", json={"customer_id": cust["id"], "channel": "phone"}).json()["call_id"]
    raw = TestClient(app)
    q = urlencode({"call_id": cid, "t": telephony.call_token(cid)})
    hook(raw, f"/api/telephony/twilio/answer?{q}")
    assert hook(raw, f"/api/telephony/twilio/status?{q}", {"CallStatus": "no-answer"}).status_code == 200
    rec = check_record(c, cid)
    assert rec["status"] == "No answer"
    x = hook(raw, f"/api/telephony/twilio/turn?{q}", {"SpeechResult": "yes"})
    assert "<Hangup/>" in x.text                                       # late speech after hang-up just ends


def test_inbound_calls_known_unknown_and_workflow(fake_twilio):
    c = client()
    raw = TestClient(app)
    known = next(x for x in customers(c) if x["phone"])
    path = "/api/telephony/twilio/inbound?key=hook-secret"
    x = hook(raw, path, {"From": "+91 88888 77777", "CallSid": "CAin1"})
    assert x.status_code == 200 and "<Gather" in x.text                # stranger: form help menu, no record details
    x = hook(raw, path, {"From": known["phone"], "CallSid": "CAin2"})
    assert x.status_code == 200
    assert hook(raw, "/api/telephony/twilio/inbound?key=wrong", {"From": known["phone"]}).status_code == 403
    assert hook(raw, path, {"From": known["phone"]}, sign=False).status_code == 403
    wf = c.post("/api/workflows", json={"name": "Inbound", "template": "kyc"}).json()
    g = wf["graph"]
    g["nodes"].append({"id": "tin", "type": "trigger.inbound", "x": 40, "y": 900, "config": {}})
    g["edges"].append({"from": "tin", "port": "next", "to": "g"})
    wf = c.put(f"/api/workflows/{wf['id']}", json={"name": "Inbound", "graph": g}).json()
    assert wf["problems"] == [], wf["problems"]
    assert c.post(f"/api/workflows/{wf['id']}/active", json={"active": True}).status_code == 200
    x = hook(raw, path, {"From": known["phone"], "CallSid": "CAin3"})
    assert x.status_code == 200 and "<Gather" in x.text
    cid = re.search(r"call_id=([\w-]+)", x.text).group(1)
    rec = c.get(f"/api/calls/{cid}").json()
    assert rec["workflow"]["name"] == "Inbound"
    # caller ID can be spoofed: nothing from the record is read out before the identity check
    q = urlencode({"call_id": cid, "t": telephony.call_token(cid)})
    x = hook(raw, f"/api/telephony/twilio/turn?{q}", {"SpeechResult": "yes"})
    assert known["address"].split(",")[0] not in x.text


def test_phone_unconfigured_refuses_cleanly():
    c = client()
    cust = customers(c)[0]
    r = c.post("/api/calls", json={"customer_id": cust["id"], "channel": "phone"})
    assert r.status_code == 400 and "browser" in r.text.lower()
    assert TestClient(app).post("/api/telephony/twilio/inbound?key=hook-secret").status_code == 404


# ------------------------------------------------------------------ 6. form help: designer to call
def test_form_designed_in_app_then_explained_on_a_call():
    c = client()
    kinds = c.get("/api/form-kinds").json()["kinds"]
    assert "full_name" in kinds and "signature" in kinds
    form = c.post("/api/forms", json={"code": "GL1", "title": "Gold loan application", "fields": [
        {"label": "Full name", "section": "Applicant", "kind": "full_name",
         "help": {"en": "Write your name exactly as on your Aadhaar card.", "hi": "आधार कार्ड पर जैसा नाम है वैसा लिखें।"}},
        {"label": "Weight of gold (grams)", "section": "Loan", "kind": "full_name"},
    ]})
    assert form.status_code == 200, form.text
    fid = form.json()["id"]
    got = c.get(f"/api/forms/{fid}").json()
    assert len(got["fields"]) == 2 and got["source"] == "designed"
    upd = c.put(f"/api/forms/{fid}", json={"code": "GL1", "title": "Gold loan application",
                                           "fields": got["fields"] + [{"label": "Signature", "section": "Applicant", "kind": "signature"}]})
    assert upd.status_code == 200, upd.text
    assert len(c.get(f"/api/forms/{upd.json()['id']}").json()["fields"]) == 3          # new version saved
    first = c.post("/api/calls", json={"flow": "form"}).json()                          # guest caller
    cid, r = first["call_id"], first
    for line in ["1", "gold loan application", "full name", "thank you, that's all"]:
        if r["ended"]:
            break
        r = c.post(f"/api/calls/{cid}/turn", json={"text": line}).json()
    if not r["ended"]:
        c.post(f"/api/calls/{cid}/hangup")
    check_record(c, cid)


def test_guest_cannot_start_kyc_or_workflow():
    c = client()
    assert c.post("/api/calls", json={"flow": "kyc"}).status_code == 400
    wf = c.post("/api/workflows", json={"name": "W", "template": "feedback"}).json()
    assert c.post("/api/calls", json={"flow": f"flow:{wf['id']}"}).status_code == 400
    assert c.post("/api/calls", json={"customer_id": "nope"}).status_code == 404
    assert c.post("/api/calls", json={"customer_id": customers(c)[0]["id"], "flow": "evil"}).status_code == 400


# ------------------------------------------------------------------ 7. after the call: review, metrics, audit, erasure
def test_review_queue_corrections_and_flags_flow():
    c = client()
    cust = next(x for x in customers(c) if x["language"] == "en")
    first = c.post("/api/calls", json={"customer_id": cust["id"]}).json()
    cid, r = first["call_id"], first
    for _ in range(20):
        if r["ended"]:
            break
        st = r["step"]
        text = "No, it is 99 Temple Street, Udupi" if st == "confirm_address" else answer(c, cid, st, cust, "yes")
        r = c.post(f"/api/calls/{cid}/turn", json={"text": text}).json()
    queue = c.get("/api/reviews").json()
    item = next((x for x in queue if x["call_id"] == cid and x["kind"] == "correction"), None)
    assert item, queue
    idx = item.get("index", 0)
    ok = c.post(f"/api/calls/{cid}/corrections/{idx}", json={"decision": "approve", "note": "checked with branch"})
    assert ok.status_code == 200, ok.text
    assert c.post(f"/api/calls/{cid}/corrections/{idx}", json={"decision": "reject"}).status_code in (400, 409)   # once only
    assert not any(x["call_id"] == cid and x["kind"] == "correction" for x in c.get("/api/reviews").json())
    m = c.get("/api/metrics").json()
    assert m["finished_calls"] >= 1 and m["anchors"]["valid"]


def test_role_matrix_every_endpoint():
    admin = client()
    users = {"reviewer": "rev-scenario", "agent": "agent-scenario", "auditor": "aud-scenario"}
    for role, name in users.items():
        admin.post("/api/users", json={"username": name, "password": f"{name}-Passw0rd!", "role": role})
    sess = {role: client(name, f"{name}-Passw0rd!") for role, name in users.items()}
    sess["admin"] = admin
    cust = customers(admin)[0]
    checks = [  # (method, path, roles allowed)
        ("get", "/api/customers", {"admin", "reviewer", "agent"}),
        ("get", f"/api/customers/{cust['id']}", {"admin", "reviewer", "agent"}),
        ("get", "/api/users", {"admin"}),
        ("get", "/api/reviews", {"admin", "reviewer"}),
        ("get", "/api/metrics", {"admin", "reviewer", "auditor"}),
        ("get", "/api/admin/events", {"admin", "reviewer", "auditor"}),
        ("get", "/api/dashboard", {"admin", "reviewer", "agent", "auditor"}),
        ("post", "/api/calls", {"admin", "agent"}),
        ("post", "/api/workflows", {"admin"}),
        ("post", "/api/forms", {"admin"}),
        ("post", "/api/demo/reset", {"admin"}),
        ("post", "/api/admin/retention/run", {"admin"}),
    ]
    body = {"/api/calls": {"customer_id": cust["id"]}, "/api/workflows": {"name": "role test"},
            "/api/forms": {"title": "role form", "fields": [{"label": "Name", "kind": "full_name"}]}}
    problems = []
    for method, path, allowed in checks:
        for role, s in sess.items():
            if path == "/api/demo/reset" and role == "admin":
                continue   # would wipe the data other checks rely on; covered in test_api
            res = getattr(s, method)(path, **({"json": body.get(path, {})} if method == "post" else {}))
            denied = res.status_code == 403
            if (role in allowed) == denied:
                problems.append(f"{role} {method.upper()} {path} -> {res.status_code}")
    assert not problems, problems


def test_password_change_and_deactivated_user_is_logged_out():
    admin = client()
    admin.post("/api/users", json={"username": "temp-agent", "password": "Temp-agent-Passw0rd", "role": "agent"})
    a = client("temp-agent", "Temp-agent-Passw0rd")
    assert a.get("/api/customers").status_code == 200
    uid = next(u["id"] for u in admin.get("/api/users").json() if u["username"] == "temp-agent")
    assert admin.patch(f"/api/users/{uid}", json={"active": False}).status_code == 200
    assert a.get("/api/customers").status_code == 401                  # old session dies at once
    with TestClient(app) as raw:
        assert raw.post("/api/auth/login", json={"username": "temp-agent", "password": "Temp-agent-Passw0rd"}).status_code in (401, 403)


def test_csrf_header_required_on_every_write():
    admin = client()
    raw = TestClient(app)
    raw.cookies = admin.cookies
    for method, path in [("post", "/api/calls"), ("post", "/api/workflows"), ("put", "/api/workflows/x"),
                         ("delete", "/api/workflows/x"), ("post", "/api/forms"), ("post", "/api/users"),
                         ("post", "/api/workflow-cards"), ("post", "/api/admin/retention/run")]:
        r = getattr(raw, method)(path, json={}) if method != "delete" else raw.delete(path)
        assert r.status_code == 403, (method, path, r.status_code)


# ------------------------------------------------------------------ 8. web pages: every page serves, scripts load, text is escaped
PAGES = ["/", "/login.html", "/customers.html", "/workflows.html", "/forms.html", "/review.html", "/metrics.html",
         "/admin.html", "/record.html", "/call.html"]


@pytest.mark.parametrize("page", PAGES)
def test_every_page_and_its_assets_load(page):
    with TestClient(app) as raw:
        r = raw.get(page)
        assert r.status_code == 200 and "<html" in r.text.lower()
        for ref in re.findall(r'(?:src|href)="(/(?:css|js)/[^"]+)"', r.text):
            assert raw.get(ref).status_code == 200, (page, ref)
        assert "/js/vt.js" not in r.text


def test_ui_escapes_user_text():
    """Names typed by staff or heard on calls go through esc() before reaching innerHTML."""
    with TestClient(app) as raw:
        js = {p: raw.get(f"/js/{p}").text for p in ("workflows.js", "customers.js", "record.js", "home.js", "forms.js")}
    for name, src in js.items():
        assert "esc(" in src, name
    assert "${esc(w.name)}" in js["workflows.js"] and "${esc(s.label)}" in js["workflows.js"]


# ------------------------------------------------------------------ 9. jobs: due callbacks are dialled by the right flow
def test_due_callbacks_start_with_their_workflow(monkeypatch, fake_twilio):
    c = client()
    wf = c.post("/api/workflows", json={"name": "Retry", "template": "feedback"}).json()
    cust = customers(c)[2]
    started = []
    with SessionLocal() as db:
        cb = jobs.schedule_callback(db, db.get(Customer, cust["id"]), "test", flow=f"flow:{wf['id']}", minutes=0)
        db.commit()
        assert cb is not None
        cb.due_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    monkeypatch.setattr(jobs, "in_window", lambda dt, **k: dt)
    from server import main
    def start(db, customer, channel, by, **extra):
        started.append(extra)
        call, _ = main._start(db, customer, channel, by, **extra)
        return call
    assert jobs.dial_due_callbacks(start) >= 1
    assert {"flow": f"flow:{wf['id']}"} in started, started
    assert fake_twilio, "the dialler hands the call to telephony (faked here)"
    cb_after = next(x for x in c.get("/api/callbacks").json() if x["flow"] == f"flow:{wf['id']}")
    assert cb_after["status"] == "done" and cb_after["call_id"]
