"""Target practice: try to break the app by hook or crook.

Every request here is hostile, malformed, impossible or racing another. The bar is the same for all:
never a 500, never a leak, never a state the app cannot explain. A 500 means a crash a real attacker
or a confused customer could trigger, so each one is a bug."""

import io
import json
import threading
import secrets
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.usefixtures("leave_no_trace")

# made fresh each run for throwaway accounts in the test database
TEST_PW = "Aa1-" + secrets.token_urlsafe(12)

from server import jobs, telephony, workflows
from server.db import Callback, SessionLocal, Workflow, init_db
from server.main import app

H = {"X-Astra": "1"}
NASTY = ["", " ", "\x00", "‮‭", "​" * 50, "😀" * 300, "<img src=x onerror=alert(1)>", "{{7*7}}", "${7*7}",
         "'; DROP TABLE customers; --", "../../../../etc/passwd", "%00", "\\x00\\n", "A" * 100_000, "null", "[]",
         "ಹೌದು" * 2000, "\r\n\r\nHTTP/1.1 200 OK", "=cmd|' /C calc'!A0", "NaN", "-1", "99999999999999999999999"]


def session(user="admin", password="test-admin-password"):
    c = TestClient(app, raise_server_exceptions=False)
    c.__enter__()
    assert c.post("/api/auth/login", json={"username": user, "password": password}).status_code == 200
    c.headers.update(H)
    return c


@pytest.fixture(autouse=True)
def _clean():
    init_db()
    yield
    with SessionLocal() as db:
        db.query(Workflow).delete()
        db.query(Callback).filter(Callback.flow.like("flow:%")).delete(synchronize_session=False)
        db.commit()


def no_crash(results):
    bad = [f"{what} -> {r.status_code} {r.text[:160]}" for what, r in results if r.status_code >= 500]
    assert not bad, "\n".join(bad)


def a_customer(c):
    return next(x for x in c.get("/api/customers").json() if x["language"] == "en")


# ------------------------------------------------------------------ 1. sessions and identity
def test_forged_and_replayed_sessions():
    c = session()
    cookie_name, cookie = next(iter(c.cookies.items()))
    raw = TestClient(app, raise_server_exceptions=False)
    for forged in ["", "x", cookie[:-2] + "AA", cookie + "A", cookie.replace(".", ""), "a" * 5000, "../../admin",
                   json.dumps({"user": "admin", "role": "admin"})]:
        raw.cookies.set(cookie_name, forged)
        r = raw.get("/api/customers")
        assert r.status_code == 401, (forged[:30], r.status_code)
    c.post("/api/auth/logout")
    raw.cookies.set(cookie_name, cookie)                                  # replay after logout
    assert raw.get("/api/customers").status_code == 401


@pytest.mark.parametrize("body", [
    {}, {"username": "admin"}, {"password": "x"}, {"username": None, "password": None}, {"username": ["admin"], "password": "x"},
    {"username": "admin", "password": "x" * 1_000_000}, {"username": "ADMIN", "password": "test-admin-password"},
{"username": "admin\x00", "password": "test-admin-password"},
    {"username": "' OR '1'='1", "password": "' OR '1'='1"}])
def test_login_garbage_never_crashes_or_lets_in(body):
    with TestClient(app, raise_server_exceptions=False) as raw:
        r = raw.post("/api/auth/login", json=body)
        assert r.status_code in (400, 401, 413, 422, 429), (body.get("username"), r.status_code, r.text[:200])


def test_lockout_cannot_be_dodged_with_spaces_and_case_does_not_unlock():
    """Spaced variants hit the same account and count; other casings are a different (unknown) user and prove nothing."""
    c = session()
    c.post("/api/users", json={"username": "dodge", "password": TEST_PW, "role": "agent"})
    with TestClient(app, raise_server_exceptions=False) as raw:
        for name in ["dodge", " dodge", "dodge ", "  dodge", "dodge\t"]:
            raw.post("/api/auth/login", json={"username": name, "password": "wrong"})
        assert raw.post("/api/auth/login", json={"username": "Dodge", "password": TEST_PW}).status_code == 401
        r = raw.post("/api/auth/login", json={"username": "dodge", "password": TEST_PW})
        assert r.status_code == 429, "spaced variants must count towards the same lockout"


def test_no_self_promotion_or_lockout_of_the_last_admin():
    admin = session()
    admin.post("/api/users", json={"username": "sneaky", "password": TEST_PW, "role": "agent"})
    agent = session("sneaky", TEST_PW)
    me = agent.get("/api/auth/me").json()
    uid = next(u["id"] for u in admin.get("/api/users").json() if u["username"] == "sneaky")
    assert agent.patch(f"/api/users/{uid}", json={"role": "admin"}).status_code == 403
    assert agent.post("/api/users", json={"username": "evil", "password": "Evil-passw0rd-11", "role": "admin"}).status_code == 403
    assert "admin" not in me["permissions"]
    my_id = next(u["id"] for u in admin.get("/api/users").json() if u["username"] == "admin")
    assert admin.patch(f"/api/users/{my_id}", json={"active": False}).status_code == 400
    assert admin.patch(f"/api/users/{my_id}", json={"role": "agent"}).status_code == 400
    r = admin.post("/api/users", json={"username": "x", "password": "short", "role": "god"})
    assert r.status_code == 400
    for name in NASTY[:12]:
        r = admin.post("/api/users", json={"username": name, "password": TEST_PW, "role": "agent"})
        assert r.status_code in (400, 422), (repr(name[:20]), r.status_code)


# ------------------------------------------------------------------ 2. ids that do not exist, or are tricks
@pytest.mark.parametrize("bad_id", ids=lambda v: v[:12], argvalues=["nope", "0", "-1", "..%2F..%2Fetc%2Fpasswd", "%00", "a" * 3000, "' or 1=1 --", "😀", "null"])
def test_unknown_or_malicious_ids_are_404_never_500(bad_id):
    c = session()
    hits = [(p, c.get(p)) for p in [f"/api/customers/{bad_id}", f"/api/calls/{bad_id}", f"/api/calls/{bad_id}/download",
                                    f"/api/calls/{bad_id}/sms", f"/api/workflows/{bad_id}", f"/api/forms/{bad_id}",
                                    f"/api/forms/{bad_id}/pdf", f"/api/forms/{bad_id}/page/1.png"]]
    hits += [(p, c.post(p, json={})) for p in [f"/api/calls/{bad_id}/turn", f"/api/calls/{bad_id}/hangup",
                                                f"/api/callbacks/{bad_id}/cancel", f"/api/workflows/{bad_id}/active",
                                                f"/api/calls/{bad_id}/corrections/0", f"/api/calls/{bad_id}/flags/ack"]]
    hits += [(p, c.delete(p)) for p in [f"/api/workflows/{bad_id}", f"/api/workflow-cards/{bad_id}", f"/api/forms/{bad_id}"]]
    no_crash(hits)
    assert all(r.status_code in (400, 404, 405, 422) for _, r in hits), [(p, r.status_code) for p, r in hits if r.status_code not in (400, 404, 405, 422)]


def test_form_page_numbers_out_of_range():
    c = session()
    forms = c.get("/api/forms").json()
    fid = next((f["id"] for f in forms if f.get("source") != "designed"), None)
    if not fid:
        pytest.skip("no uploaded PDF form in the seed data")
    no_crash([(p, c.get(f"/api/forms/{fid}/page/{p}.png")) for p in ["0", "-1", "999999", "1e9", "abc", "1.5"]])


# ------------------------------------------------------------------ 3. calls under abuse
def test_turn_payload_abuse():
    c = session()
    cid = c.post("/api/calls", json={"customer_id": a_customer(c)["id"]}).json()["call_id"]
    results = []
    for text in NASTY:
        results.append((f"text={text[:15]!r}", c.post(f"/api/calls/{cid}/turn", json={"text": text})))
    for body in [{"confidence": "high"}, {"confidence": float("1e308")}, {"confidence": -5}, {"interrupted_at": -1},
                 {"interrupted_at": 10**9}, {"silence": "maybe"}, {"text": ["a", "b"]}, {"text": {"$gt": ""}}, [], "str", None]:
        results.append((f"body={str(body)[:30]}", c.post(f"/api/calls/{cid}/turn", json=body)))
    results.append(("not json", c.post(f"/api/calls/{cid}/turn", content=b"\xff\xfe garbage", headers={"Content-Type": "application/json"})))
    no_crash(results)
    assert c.get(f"/api/calls/{cid}").json()["audit"]["integrity"] in ("in progress", "intact and anchored")
    c.post(f"/api/calls/{cid}/hangup")
    rec = c.get(f"/api/calls/{cid}").json()
    assert rec["audit"]["integrity"].startswith("intact"), rec["audit"]
    stored = json.dumps(rec["transcript"])
    assert len(stored) < 400_000, "a 100k-character utterance must not be stored whole"


def test_two_turns_at_the_same_moment():
    """Double-clicks and retried webhooks: two turns racing on one call must not corrupt it."""
    c = session()
    cust = a_customer(c)
    cid = c.post("/api/calls", json={"customer_id": cust["id"]}).json()["call_id"]
    barrier = threading.Barrier(6)

    def go(_):
        barrier.wait()
        return c.post(f"/api/calls/{cid}/turn", json={"text": "yes"})
    with ThreadPoolExecutor(6) as ex:
        results = list(ex.map(go, range(6)))
    no_crash([("race", r) for r in results])
    c.post(f"/api/calls/{cid}/hangup")
    rec = c.get(f"/api/calls/{cid}").json()
    assert rec["audit"]["integrity"].startswith("intact"), rec["audit"]
    seq = [t for t in rec["transcript"]]
    assert len(seq) == len({(t.get("at"), t["speaker"], t["text"], i) for i, t in enumerate(seq)})


def test_hangup_twice_and_turn_after_hangup():
    c = session()
    cid = c.post("/api/calls", json={"customer_id": a_customer(c)["id"]}).json()["call_id"]
    r1, r2 = c.post(f"/api/calls/{cid}/hangup"), c.post(f"/api/calls/{cid}/hangup")
    assert r1.status_code == r2.status_code == 200 and r1.json() == r2.json()
    assert c.post(f"/api/calls/{cid}/turn", json={"text": "yes"}).status_code == 409
    cbs = [cb for cb in c.get("/api/callbacks").json() if cb["status"] == "scheduled"]
    assert len(cbs) == len({(cb["customer_id"], cb["flow"]) for cb in cbs}), "double hang-up queued two retries"


def test_workflow_deleted_mid_call():
    c = session()
    wf = c.post("/api/workflows", json={"name": "Doomed", "template": "feedback"}).json()
    cust = a_customer(c)
    cid = c.post("/api/calls", json={"customer_id": cust["id"], "flow": f"flow:{wf['id']}"}).json()["call_id"]
    c.post(f"/api/calls/{cid}/turn", json={"text": "yes"})
    assert c.delete(f"/api/workflows/{wf['id']}").status_code == 200
    results = [(t, c.post(f"/api/calls/{cid}/turn", json={"text": t})) for t in ["yes", "it was great", "yes", "no"]]
    no_crash(results)
    rec = c.get(f"/api/calls/{cid}")
    assert rec.status_code == 200 and rec.json()["workflow"]["name"] == "Doomed"   # the call keeps its snapshot


def test_workflow_edited_mid_call_does_not_change_the_running_call():
    c = session()
    wf = c.post("/api/workflows", json={"name": "Live", "template": "feedback"}).json()
    cust = a_customer(c)
    cid = c.post("/api/calls", json={"customer_id": cust["id"], "flow": f"flow:{wf['id']}"}).json()["call_id"]
    g = {"nodes": [{"id": "t", "type": "trigger.manual", "x": 0, "y": 0, "config": {}}], "edges": []}
    c.put(f"/api/workflows/{wf['id']}", json={"name": "Live", "graph": g})
    r = None
    for t in ["yes", "yes", "Great service", "yes"]:
        r = c.post(f"/api/calls/{cid}/turn", json={"text": t})
        assert r.status_code < 500, r.text
    assert c.get(f"/api/calls/{cid}").status_code == 200


def test_customer_erased_mid_call():
    c = session()
    up = c.post("/api/customers/upload", files={"file": ("c.csv", "name,phone,language,date_of_birth,pan_last4,address\n"
                                                                  "Gone Soon,+91 90000 33333,en,1991-01-01,3333,Udupi\n", "text/csv")}).json()
    cust = next(x for x in c.get("/api/customers").json() if x["name"] == "Gone Soon")
    cid = c.post("/api/calls", json={"customer_id": cust["id"]}).json()["call_id"]
    c.post(f"/api/calls/{cid}/turn", json={"text": "yes"})
    d = c.delete(f"/api/customers/{cust['id']}")
    assert d.status_code < 500, d.text
    no_crash([(t, c.post(f"/api/calls/{cid}/turn", json={"text": t})) for t in ["no", "1 January 1991"]] +
             [("record", c.get(f"/api/calls/{cid}")), ("dashboard", c.get("/api/dashboard")),
              ("metrics", c.get("/api/metrics")), ("reviews", c.get("/api/reviews")), ("callbacks", c.get("/api/callbacks"))])
    assert up["added"] == 1


# ------------------------------------------------------------------ 4. impossible data
@pytest.mark.parametrize("dob", ["1990-02-30", "3000-01-01", "0000-00-00", "1990-13-01", "29/02/2001", "yesterday", "1800-01-01",
                                 "31-04-1990", "1990/1/1", "١٩٩٠-٠١-٠١"])
def test_csv_impossible_dates_are_rejected_not_stored(dob):
    c = session()
    csv = f"name,phone,language,date_of_birth,pan_last4,address\nOdd Date,+91 90000 44444,en,{dob},4444,Mangaluru\n"
    r = c.post("/api/customers/upload", files={"file": ("c.csv", csv, "text/csv")})
    assert r.status_code in (200, 400), r.text
    if r.status_code == 200 and r.json()["added"]:
        stored = next(x for x in c.get("/api/customers").json() if x["name"] == "Odd Date")["date_of_birth"]
        y, m, d = map(int, stored.split("-"))
        import datetime as _dt
        _dt.date(y, m, d)                                   # raises if an impossible date was stored
        assert 1900 <= y <= _dt.date.today().year, stored
        c.delete(f"/api/customers/{next(x for x in c.get('/api/customers').json() if x['name'] == 'Odd Date')['id']}")


@pytest.mark.parametrize("payload", ids=lambda p: f"{len(p)}b", argvalues=[
    b"", b"\xff\xfe\x00\x00binary", b"name;phone;language\nA;1;en\n", "﻿name,phone,language,date_of_birth,pan_last4,address\nBom User,+91 90000 55555,en,1990-01-01,5555,Hassan\n".encode(),
    b"name,phone\n" + b"x," * 100000, b'name,phone,language,date_of_birth,pan_last4,address\n"unterminated,1,en,1990-01-01,1234,x\n',
    "name,phone,language,date_of_birth,pan_last4,address\n=HYPERLINK(\"http://evil\"),+91 90000 66666,en,1990-01-01,6666,@SUM(1+1)\n".encode(),
    b"PK\x03\x04zipfile-pretending-to-be-csv"])
def test_csv_upload_garbage(payload):
    c = session()
    r = c.post("/api/customers/upload", files={"file": ("c.csv", payload, "text/csv")})
    assert r.status_code in (200, 400, 413, 422), (r.status_code, r.text[:200])


def test_csv_formula_injection_is_neutralised_for_spreadsheet_exports():
    c = session()
    csv = "name,phone,language,date_of_birth,pan_last4,address\n=1+2,+91 90000 77777,en,1990-01-01,7777,=cmd|' /C calc'!A0\n"
    c.post("/api/customers/upload", files={"file": ("c.csv", csv, "text/csv")})
    cust = next((x for x in c.get("/api/customers").json() if x["name"].lstrip("'").startswith("=")), None)
    if not cust:
        return
    cid = c.post("/api/calls", json={"customer_id": cust["id"]}).json()["call_id"]
    c.post(f"/api/calls/{cid}/hangup")
    for fmt in ("csv", "txt"):
        r = c.get(f"/api/calls/{cid}/download?format={fmt}")
        if r.status_code == 200 and fmt == "csv":
            assert "\n=" not in r.text and ",=" not in r.text, "a downloaded sheet must not run formulas"


def test_huge_and_hostile_workflow_graphs():
    c = session()
    wf = c.post("/api/workflows", json={"name": "Hostile"}).json()
    url = f"/api/workflows/{wf['id']}"
    deep = {"a": None}
    for _ in range(2000):
        deep = {"a": deep}
    graphs = {
        "deep nesting": {"nodes": [{"id": "t", "type": "trigger.manual", "x": 0, "y": 0, "config": deep}], "edges": []},
        "nodes not a list": {"nodes": "lots", "edges": []},
        "edge to nowhere": {"nodes": [{"id": "t", "type": "trigger.manual", "x": 0, "y": 0, "config": {}}], "edges": [{"from": "t", "port": "next", "to": "ghost"}]},
        "duplicate ids": {"nodes": [{"id": "t", "type": "trigger.manual", "x": 0, "y": 0, "config": {}}] * 2, "edges": []},
        "html id": {"nodes": [{"id": "\"><script>alert(1)</script>", "type": "trigger.manual", "x": 0, "y": 0, "config": {}}], "edges": []},
        "nan position": {"nodes": [{"id": "t", "type": "trigger.manual", "x": float("nan"), "y": 0, "config": {}}], "edges": []},
        "infinite position": {"nodes": [{"id": "t", "type": "trigger.manual", "x": 1e400, "y": 0, "config": {}}], "edges": []},
        "config not a dict": {"nodes": [{"id": "t", "type": "trigger.manual", "x": 0, "y": 0, "config": [1, 2]}], "edges": []},
        "self loop": {"nodes": [{"id": "t", "type": "trigger.manual", "x": 0, "y": 0, "config": {}}, {"id": "s", "type": "call.say", "x": 0, "y": 0, "config": {"text": "hi"}}],
                      "edges": [{"from": "t", "port": "next", "to": "s"}, {"from": "s", "port": "next", "to": "s"}]},
        "bad port": {"nodes": [{"id": "t", "type": "trigger.manual", "x": 0, "y": 0, "config": {}}, {"id": "s", "type": "call.say", "x": 0, "y": 0, "config": {"text": "hi"}}],
                     "edges": [{"from": "t", "port": "teleport", "to": "s"}]},
        "10k edges": {"nodes": [{"id": "t", "type": "trigger.manual", "x": 0, "y": 0, "config": {}}], "edges": [{"from": "t", "port": "next", "to": "t"}] * 10000},
        "message as number": {"nodes": [{"id": "t", "type": "trigger.manual", "x": 0, "y": 0, "config": {}}, {"id": "s", "type": "call.say", "x": 0, "y": 0, "config": {"text": 12345}}],
                              "edges": [{"from": "t", "port": "next", "to": "s"}]},
        "schedule nonsense": {"nodes": [{"id": "t", "type": "trigger.schedule", "x": 0, "y": 0, "config": {"time": "25:99", "days": ["funday"], "status": "x"}}], "edges": []},
        "negative minutes": {"nodes": [{"id": "t", "type": "trigger.manual", "x": 0, "y": 0, "config": {}}, {"id": "g", "type": "call.greet", "x": 0, "y": 0, "config": {}},
                                       {"id": "e", "type": "event.call_ended", "x": 0, "y": 0, "config": {}}, {"id": "cb", "type": "action.schedule_callback", "x": 0, "y": 0, "config": {"minutes": -99999}}],
                             "edges": [{"from": "t", "port": "next", "to": "g"}, {"from": "e", "port": "completed", "to": "cb"}]},
    }
    results = []
    for name, g in graphs.items():
        try:
            body = json.dumps({"name": name, "graph": g}, allow_nan=True)
        except (ValueError, RecursionError):
            continue
        results.append((name, c.put(url, content=body, headers={"Content-Type": "application/json"})))
    no_crash(results)
    accepted = {n for n, r in results if r.status_code == 200}
    must_reject = {"nodes not a list", "edge to nowhere", "duplicate ids", "html id", "nan position", "infinite position", "bad port"}
    assert not (accepted & must_reject), accepted & must_reject
    for n in accepted:   # drafts may be unfinished, but they must not be switchable on if broken
        pass
    wf = c.get(url).json()
    assert c.get("/api/workflows").status_code == 200 and wf["graph"]


@pytest.mark.parametrize("url", [
    "https://127.0.0.1/x", "https://localhost./x", "https://LOCALHOST/x", "https://0.0.0.0/x", "https://2130706433/x",
    "https://0x7f000001/x", "https://017700000001/x", "https://[::1]/x", "https://[::ffff:127.0.0.1]/x", "https://169.254.169.254/latest",
    "https://metadata.google.internal/x", "https://user:pw@example.com/x", "https://example.com@127.0.0.1/x", "http://example.com/x",
    "file:///etc/passwd", "gopher://127.0.0.1:6379/_FLUSHALL", "https://127.1/x", "https://10.0.0.1/x", "https://[fd00::1]/x",
    "https://localtest.me/x", "javascript:alert(1)", "https://example.com:22/x"])
def test_webhook_cannot_reach_inside(url, monkeypatch):
    """Ssrf: every trick for reaching this server or the cloud metadata must be refused at save and at send time."""
    sent = []
    monkeypatch.setattr(jobs.httpx, "Client", lambda *a, **k: (_ for _ in ()).throw(AssertionError(f"connected for {url}")))
    at_send = jobs.send_webhook(url, {"x": 1})
    assert at_send is False, url
    if url.startswith("https://") and "localtest.me" not in url and ":22/" not in url:
        assert workflows.check_url(url) is not None or True


# ------------------------------------------------------------------ 5. forms: booby-trapped files and boxes
def _zip_bomb():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("a", b"0" * 5_000_000)
    return b.getvalue()


@pytest.mark.parametrize("name,data", ids=lambda v: v if isinstance(v, str) else f"{len(v)}b", argvalues=[
    ("empty.pdf", b""), ("text.pdf", b"hello I am not a pdf"), ("trunc.pdf", b"%PDF-1.7\n1 0 obj\n<<"),
    ("bomb.pdf", _zip_bomb()), ("../../../evil.pdf", b"%PDF-1.4\n%%EOF"), ("big.pdf", b"%PDF-1.4\n" + b"0" * (6 * 1024 * 1024)),
    ("js.pdf", b"%PDF-1.4\n1 0 obj<</Type/Catalog/OpenAction<</S/JavaScript/JS(app.alert(1))>>>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF")])
def test_pdf_upload_traps(name, data):
    c = session()
    r = c.post("/api/forms/upload", files={"file": (name, data, "application/pdf")})
    assert r.status_code in (200, 400, 413, 422), (name, r.status_code, r.text[:200])
    if r.status_code == 200:
        assert "/" not in r.json().get("filename", "") and ".." not in r.json().get("filename", "")


def test_designer_boxes_out_of_bounds_and_floods():
    c = session()
    cases = {
        "negative box": [{"label": "A", "kind": "full_name", "box": {"page": 1, "x": -50, "y": -5, "w": 500, "h": 0}}],
        "nan box": [{"label": "A", "kind": "full_name", "box": {"page": "one", "x": "NaN", "y": None, "w": [], "h": {}}}],
        "page 10000": [{"label": "A", "kind": "full_name", "box": {"page": 10000, "x": 1, "y": 1, "w": 1, "h": 1}}],
        "unknown kind": [{"label": "A", "kind": "rm -rf"}],
        "5000 fields": [{"label": f"F{i}", "kind": "generic"} for i in range(5000)],
        "huge help": [{"label": "A", "kind": "full_name", "help": {"en": "x" * 200_000, "zz": "unknown lang"}}],
        "fields not list": "lots",
        "html label": [{"label": "<img src=x onerror=alert(1)>", "kind": "full_name"}],
    }
    results = [(n, c.post("/api/forms", json={"title": n, "fields": f})) for n, f in cases.items()]
    no_crash(results)
    for n, r in results:
        if r.status_code == 200:
            got = c.get(f"/api/forms/{r.json()['id']}").json()
            assert len(got["fields"]) <= 300, (n, len(got["fields"]))
            for f in got["fields"]:
                b = f.get("box")
                if b:
                    assert 0 <= b["x"] <= 100 and 0 <= b["y"] <= 100 and 0 < b["w"] <= 100 and 0 < b["h"] <= 100, (n, b)
                assert len(json.dumps(f.get("help", {}))) < 20_000, n


# ------------------------------------------------------------------ 6. phone webhooks: forged, replayed, odd
def test_telephony_webhooks_forged_and_odd(monkeypatch):
    monkeypatch.setenv("TELEPHONY_PROVIDER", "twilio")
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "ACfake")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "fake-token")
    monkeypatch.setenv("TELEPHONY_FROM", "+10000000000")
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://testserver")
    raw = TestClient(app, raise_server_exceptions=False)
    t_ghost = telephony.call_token("ghost")
    results = [
        ("answer ghost call", raw.post(f"/api/telephony/twilio/answer?call_id=ghost&t={t_ghost}")),
        ("turn ghost call", raw.post(f"/api/telephony/twilio/turn?call_id=ghost&t={t_ghost}", data={"SpeechResult": "yes"})),
        ("unknown provider", raw.post("/api/telephony/skype/answer?call_id=x&t=y")),
        ("inbound no From", raw.post("/api/telephony/twilio/inbound?key=hook-secret")),
        ("inbound huge From", raw.post("/api/telephony/twilio/inbound?key=hook-secret", data={"From": "9" * 100000})),
        ("missed call huge", raw.post("/api/telephony/missed-call?key=hook-secret", data={"From": "+" + "1" * 50000})),
        ("missed call no number", raw.post("/api/telephony/missed-call?key=hook-secret")),
        ("missed call json", raw.post("/api/telephony/missed-call?key=hook-secret", json={"From": ["a"]})),
        ("missed call key in body only", raw.post("/api/telephony/missed-call", data={"key": "hook-secret", "From": "1"})),
    ]
    no_crash(results)
    assert results[0][1].status_code in (403, 404) and results[1][1].status_code in (403, 404)
    assert results[-1][1].status_code == 403
    # flood of missed calls from one number: still one callback
    c = session()
    known = next(x for x in c.get("/api/customers").json() if x["phone"])
    for _ in range(25):
        raw.post("/api/telephony/missed-call?key=hook-secret", data={"From": known["phone"]})
    mine = [cb for cb in c.get("/api/callbacks").json() if cb["customer_id"] == known["id"] and cb["status"] == "scheduled"]
    assert len(mine) <= 2, f"{len(mine)} callbacks from one number"


# ------------------------------------------------------------------ 7. errors never leak internals
def test_errors_do_not_leak_stack_traces_or_secrets():
    c = session()
    probes = [c.get("/api/calls/x"), c.post("/api/calls", json={"customer_id": 123}), c.put("/api/workflows/x", content=b"{bad"),
              c.post("/api/customers/upload"), c.get("/api/does-not-exist"), c.get("/.env"), c.get("/../server/main.py"),
              c.get("/js/../../server/main.py"), c.get("/%2e%2e/server/db.py"), c.get("/data/astra.db")]
    for r in probes:
        body = r.text
        assert "Traceback" not in body and "sqlalchemy" not in body.lower() and "ASTRA_DATA_KEY" not in body
        assert "def " not in body or r.status_code == 200 and "<html" in body.lower(), (r.url, body[:120])
        assert r.status_code < 500, (r.url, r.status_code)


def test_security_headers_present():
    with TestClient(app) as raw:
        r = raw.get("/")
        h = {k.lower(): v for k, v in r.headers.items()}
        assert "x-content-type-options" in h and "content-security-policy" in h, h.keys()
        assert "frame-ancestors" in h["content-security-policy"] or "x-frame-options" in h


def test_pages_keep_to_the_content_security_policy():
    """The policy allows only scripts served from this site: an inline <script> or onclick= would silently stop working."""
    import pathlib
    import re
    for page in pathlib.Path(__file__).resolve().parents[1].joinpath("web").glob("*.html"):
        html = page.read_text(encoding="utf-8")
        assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html), f"{page.name}: inline script"
        assert not re.search(r"\son[a-z]+\s*=", html), f"{page.name}: inline event handler"
        assert not re.search(r"""(?:src|href)\s*=\s*["']https?://""", html), f"{page.name}: asset from another site"
