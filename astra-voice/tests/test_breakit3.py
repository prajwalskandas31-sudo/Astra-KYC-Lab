"""Target practice, round three: try to destroy it.

Rounds one and two covered single hostile requests, races, floods and cheating customers. This round
goes after what is left: the XML the phone network reads, the files on disk, the size of a request,
what is visible without logging in, what survives an erasure, private numbers said aloud, numbers in
Indian scripts, endless calls, the background worker, broken settings and a corrupted audit log.
Dummy data only; no real provider is ever reached."""

import os
import secrets
import threading
import xml.etree.ElementTree as ET   # parses only XML this app itself produced
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.usefixtures("leave_no_trace")

from server import anchors, jobs, telephony, workflows
from server.db import Call, Callback, SessionLocal, SmsLog, StaffEvent, Workflow
from server.main import app, new_call
from tests.test_breakit import no_crash, session
from tests.test_breakit2 import dummy_phone, new_customer, to_step, upload
from tests.test_scenarios import answer, drive, fake_twilio, hook  # noqa: F401  (fake_twilio is a fixture)

RAW = lambda: TestClient(app, raise_server_exceptions=False)   # noqa: E731  (no login)


# ------------------------------------------------------------------ 1. the phone network's XML
@pytest.mark.parametrize("name", ["Ravi\x0bKumar", "Ravi\x00Kumar", "Ravi\x1bKumar", "Ravi ￾ Kumar", "R&D <Kumar> \"x\""])
def test_odd_characters_in_a_name_do_not_break_the_phone_call(fake_twilio, name):
    """One invisible character pasted from a spreadsheet must not make every call to that person fail."""
    c = session()
    phone = dummy_phone()
    upload(c, f'"{name}",{phone},en,1990-04-12,4321,12 Test Street\n')
    cust = next((x for x in c.get("/api/customers").json() if x["phone"].replace(" ", "").endswith(phone[-10:])), None)
    if cust is None:
        return   # refused at upload: also fine
    cid = c.post("/api/calls", json={"customer_id": cust["id"], "channel": "phone"}).json()["call_id"]
    t = telephony.call_token(cid)
    r = hook(RAW(), f"/api/telephony/twilio/answer?call_id={cid}&t={t}")
    assert r.status_code == 200
    ET.fromstring(r.content)   # Twilio rejects XML that does not parse: the call would drop with "application error"


def test_every_language_says_valid_xml(fake_twilio):
    for lang in ("en", "hi", "kn", "ta", "te", "mr", "bn", "gu", "ml", "pa", "or"):
        xml = telephony.response_xml("twilio", "नमस्ते <b>&</b> \x0b", lang, "c1", False, slow=True)
        ET.fromstring(xml.encode())


# ------------------------------------------------------------------ 2. files and requests
@pytest.mark.parametrize("path", ["/../server/main.py", "/%2e%2e/server/main.py", "/js/../../server/main.py", "/..%2fserver%2fmain.py",
                                  "/..%5cserver%5cmain.py", "/.env", "/data/astra.db", "/../data/astra.db", "/%2e%2e%2f%2e%2e%2fetc/passwd",
                                  "/server/main.py", "/.git/config", "/web/../server/security.py"])
def test_no_file_outside_the_web_folder_is_served(path):
    r = RAW().get(path)
    assert not (r.status_code == 200 and (b"FastAPI" in r.content or b"[core]" in r.content or b"SQLite" in r.content
                                          or b"root:" in r.content or b"ASTRA_" in r.content)), path


@pytest.mark.parametrize("path,kind", [("/api/calls", "json"), ("/api/auth/login", "json"), ("/api/workflows", "json"),
                                       ("/api/customers/upload", "multipart")])
def test_a_huge_request_is_refused_before_it_is_read(path, kind):
    """A 40 MB body would otherwise be held in memory; a few of those at once take the server down."""
    c = session()
    big = b"x" * (40 * 1024 * 1024)
    if kind == "json":
        r = c.post(path, content=b'{"name":"' + big + b'"}', headers={"Content-Type": "application/json"})
    else:
        r = c.post(path, files={"file": ("big.csv", big, "text/csv")})
    assert r.status_code == 413, (path, r.status_code)


def test_odd_http_methods():
    raw = RAW()
    results = [(m, raw.request(m, p)) for m in ("OPTIONS", "TRACE", "PATCH", "DELETE", "HEAD", "PROPFIND")
               for p in ("/", "/api/health", "/api/calls", "/login.html")]
    no_crash(results)
    assert all(r.status_code != 200 for m, r in results if m == "TRACE")


def test_settings_visible_without_logging_in_are_only_what_the_login_page_needs():
    cfg = RAW().get("/api/config").json()
    leaked = {k for k in ("provider", "sms", "telephony", "conversation_model", "retention_days") if k in cfg}
    assert not leaked, f"anyone on the internet can read: {sorted(leaked)}"
    assert session().get("/api/config").json().get("telephony") is not None, "logged-in pages still get the full settings"


# ------------------------------------------------------------------ 3. erasure
def test_erasing_a_customer_leaves_nothing_behind():
    c = session()
    marker = f"Zz{secrets.token_hex(4)}"
    cust = new_customer(c, name=f"Erase {marker}")
    first = c.post("/api/calls", json={"customer_id": cust["id"]}).json()
    cid = first["call_id"]
    to_step(c, cid, first, cust, "otp")       # an SMS code goes out
    c.post(f"/api/calls/{cid}/hangup")       # a callback is scheduled
    assert c.delete(f"/api/customers/{cust['id']}").status_code == 200
    with SessionLocal() as db:
        assert not db.query(SmsLog).filter(SmsLog.call_id == cid).count(), "SMS log rows for the erased person's calls remain"
        assert not db.query(Callback).filter(Callback.customer_id == cust["id"]).count()
        assert not db.query(Call).filter(Call.customer_id == cust["id"]).count()
        assert not any(marker in (e.detail or "") + (e.target or "") for e in db.query(StaffEvent))
    db_file = os.environ["DATABASE_PATH"]
    for f in (db_file, db_file + "-wal"):
        if os.path.exists(f):
            assert marker.encode() not in open(f, "rb").read(), f"the name is still readable in {os.path.basename(f)}"


# ------------------------------------------------------------------ 4. private numbers said aloud
def _transcript(c, cid):
    return " ".join(t["text"] for t in c.get(f"/api/calls/{cid}").json()["transcript"])


@pytest.mark.parametrize("said,secret", [
    ("my card is 4111 1111 1111 1111", "4111 1111 1111 1111"),
    ("card number 5500005555555559", "5500005555555559"),
    ("account number 123456789012345", "123456789012345"),
    ("my bank OTP is 482913", "482913"),
    ("aadhaar 2345 6789 0123", "2345 6789 0123"),
    ("pan ABCPK1234Q", "ABCPK1234Q"),
])
def test_private_numbers_said_aloud_are_not_kept(said, secret):
    c = session()
    cust = new_customer(c)
    first = c.post("/api/calls", json={"customer_id": cust["id"]}).json()
    cid = first["call_id"]
    r = to_step(c, cid, first, cust, "confirm_name")
    c.post(f"/api/calls/{cid}/turn", json={"text": said})
    assert secret not in _transcript(c, cid) and secret.replace(" ", "") not in _transcript(c, cid).replace(" ", ""), said


def test_a_correction_cannot_smuggle_an_aadhaar_number_into_the_record():
    c = session()
    cust = new_customer(c)
    first = c.post("/api/calls", json={"customer_id": cust["id"]}).json()
    cid = first["call_id"]
    to_step(c, cid, first, cust, "confirm_name")
    r = c.post(f"/api/calls/{cid}/turn", json={"text": "yes"}).json()                       # name ok -> address
    r = c.post(f"/api/calls/{cid}/turn", json={"text": "no, it is 2345 6789 0123 MG Road Mysuru"}).json()
    r = c.post(f"/api/calls/{cid}/turn", json={"text": "yes"}).json()
    pending = [x for x in c.get("/api/reviews").json() if x["kind"] == "correction" and x["call_id"] == cid]
    for p in pending:
        assert "2345 6789 0123" not in p["new"] and "234567890123" not in p["new"], p
        c.post(f"/api/calls/{cid}/corrections/{p['index']}", json={"decision": "approve"})
    assert "2345 6789" not in c.get(f"/api/customers/{cust['id']}").json()["address"]


# ------------------------------------------------------------------ 5. numbers in Indian scripts
@pytest.mark.parametrize("script", ["०१२३४५६७८९", "೦೧೨೩೪೫೬೭೮೯", "௦௧௨௩௪௫௬௭௮௯", "౦౧౨౩౪౫౬౭౮౯", "০১২৩৪৫৬৭৮৯", "૦૧૨૩૪૫૬૭૮૯", "൦൧൨൩൪൫൬൭൮൯", "੦੧੨੩੪੫੬੭੮੯", "୦୧୨୩୪୫୬୭୮୯"])
def test_pan_and_code_digits_in_every_indian_script(script):
    """Speech recognition in Hindi or Kannada may write digits in that script; they must still count."""
    c = session()
    cust = new_customer(c)
    local = lambda s: "".join(script[int(ch)] if ch.isdigit() else ch for ch in s)   # noqa: E731
    first = c.post("/api/calls", json={"customer_id": cust["id"]}).json()
    cid = first["call_id"]
    r = to_step(c, cid, first, cust, "dob")
    assert r["step"] == "dob", r
    r = c.post(f"/api/calls/{cid}/turn", json={"text": "1 January 1950"}).json()        # wrong DOB -> PAN
    assert r["step"] == "pan", r
    r = c.post(f"/api/calls/{cid}/turn", json={"text": local(" ".join(cust["pan_last4"]))}).json()
    assert r["step"] == "otp", f"PAN in {script[:3]}... digits not understood: {r['step']}"
    from tests.test_api import sms_code
    r = c.post(f"/api/calls/{cid}/turn", json={"text": local(" ".join(sms_code(c, cid)))}).json()
    assert r["step"] == "confirm_name", f"SMS code in {script[:3]}... digits not understood"


# ------------------------------------------------------------------ 6. calls that never end
def test_a_customer_who_never_answers_properly_does_not_keep_the_line_forever():
    c = session()
    cust = new_customer(c)
    first = c.post("/api/calls", json={"customer_id": cust["id"]}).json()
    cid, r, n = first["call_id"], first, 0
    lines = ["hmm", "what", "sorry?", "repeat", "wait", "hello?", "who is this", "one minute"]
    while not r.get("ended") and n < 400:
        r = c.post(f"/api/calls/{cid}/turn", json={"text": lines[n % len(lines)]}).json()
        n += 1
    assert r.get("ended"), "after 400 turns the call is still going"
    assert n <= 60, f"a call that goes nowhere should be handed to staff sooner than {n} turns"


def test_a_workflow_loop_cannot_keep_a_call_going_forever():
    c = session()
    graph = {"nodes": [{"id": "t", "type": "trigger.manual", "x": 0, "y": 0, "config": {}},
                       {"id": "g", "type": "call.greet", "x": 0, "y": 0, "config": {}},
                       {"id": "a", "type": "call.ask_text", "x": 0, "y": 0, "config": {"question": "Anything else?", "save_as": "x"}}],
             "edges": [{"from": "t", "port": "next", "to": "g"}, {"from": "g", "port": "next", "to": "a"}, {"from": "a", "port": "next", "to": "a"}]}
    wf = c.post("/api/workflows", json={"name": "Loop"}).json()
    saved = c.put(f"/api/workflows/{wf['id']}", json={"graph": graph})
    if saved.status_code != 200:
        return   # the builder refuses the loop: fine
    r = c.post("/api/calls", json={"customer_id": new_customer(c)["id"], "flow": f"flow:{wf['id']}"})
    if r.status_code != 200:
        return
    cid, out, n = r.json()["call_id"], r.json(), 0
    while not out.get("ended") and n < 300:
        out = c.post(f"/api/calls/{cid}/turn", json={"text": "yes there is more"}).json()
        n += 1
    assert out.get("ended"), "a looping workflow kept the call open for 300 turns"


# ------------------------------------------------------------------ 7. switching on two workflows at the same moment
def test_two_workflows_switched_on_for_one_trigger_at_once():
    c = session()
    ids = []
    for name in ("Race A", "Race B", "Race C", "Race D"):
        wf = c.post("/api/workflows", json={"name": name, "template": next(iter(workflows.TEMPLATES))}).json()
        ids.append(wf["id"])
    barrier = threading.Barrier(len(ids))

    def go(i):
        barrier.wait()
        return c.post(f"/api/workflows/{i}/active", json={"active": True})
    with ThreadPoolExecutor(len(ids)) as ex:
        results = list(ex.map(go, ids))
    no_crash([("activate", r) for r in results])
    with SessionLocal() as db:
        on = [w for w in db.query(Workflow).filter(Workflow.id.in_(ids), Workflow.active.is_(True))]
    assert len(on) <= 1, f"{len(on)} workflows now answer the same trigger"


# ------------------------------------------------------------------ 8. the background worker
def test_worker_survives_broken_callbacks_and_still_dials_the_good_one(fake_twilio):
    c = session()
    good, gone_wf = new_customer(c), new_customer(c)
    with SessionLocal() as db:
        past = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.add(Callback(customer_id=gone_wf["id"], source="staff", flow="flow:deleted-workflow", due_at=past))
        db.add(Callback(customer_id=good["id"], source="staff", due_at=past))
        db.commit()
    n = jobs.dial_due_callbacks(new_call)
    assert n >= 1 and any(to.replace(" ", "").endswith(good["phone"].replace(" ", "")[-10:]) for to, _ in fake_twilio)
    with SessionLocal() as db:
        bad = db.query(Callback).filter(Callback.customer_id == gone_wf["id"], Callback.flow == "flow:deleted-workflow").one()
        assert bad.status == "failed" and bad.last_error


def test_a_bad_calling_window_setting_does_not_break_hang_ups(monkeypatch):
    monkeypatch.setenv("CALL_WINDOW", "nine-to-five")
    c = session()
    cid = c.post("/api/calls", json={"customer_id": new_customer(c)["id"]}).json()["call_id"]
    no_crash([("hangup", c.post(f"/api/calls/{cid}/hangup"))])


@pytest.mark.parametrize("ist_time,expect_next_day", [("18:00", True), ("20:30", True), ("23:59", True), ("00:05", False), ("08:59", False), ("12:00", False), ("17:59", False)])
def test_callbacks_land_inside_calling_hours(ist_time, expect_next_day, monkeypatch):
    monkeypatch.setenv("CALL_WINDOW", "09:00-18:00")
    ist = timezone(timedelta(hours=5, minutes=30))
    h, m = map(int, ist_time.split(":"))
    local = datetime(2026, 12, 11, h, m, tzinfo=ist)
    due = jobs.in_window(local.astimezone(timezone.utc)).astimezone(ist)
    assert 9 <= due.hour < 18, due
    assert (due.date() > local.date()) == expect_next_day, due


# ------------------------------------------------------------------ 9. a corrupted audit log on disk
def test_a_corrupted_anchor_file_is_reported_not_crashed_on():
    c = session()
    cust = new_customer(c)
    first = c.post("/api/calls", json={"customer_id": cust["id"]}).json()
    drive(c, first["call_id"], first, cust)
    path = os.environ["ANCHOR_LOG_PATH"]
    saved = open(path, "rb").read()
    try:
        with open(path, "ab") as f:
            f.write(b"\x00\xff not json at all\n{\"half\": \n")
        no_crash([("metrics", c.get("/api/metrics")), ("record", c.get(f"/api/calls/{first['call_id']}")),
                  ("anchors", c.get("/api/admin/anchors"))])
        assert anchors.verify_log().get("ok") is not True, "a damaged anchor file must not read as fine"
    finally:
        open(path, "wb").write(saved)


# ------------------------------------------------------------------ 10. the app with nobody in it (last: wipes customers)
def test_every_page_with_no_customers_at_all():
    c = session()
    for x in c.get("/api/customers").json():
        c.delete(f"/api/customers/{x['id']}")
    no_crash([(p, c.get(p)) for p in ("/api/dashboard", "/api/metrics", "/api/reviews", "/api/customers", "/api/callbacks",
                                       "/api/language-review", "/api/admin/events", "/api/admin/anchors", "/api/forms", "/api/workflows")])
    assert c.post("/api/demo/reset").status_code == 200


def test_direction_override_characters_cannot_disguise_a_name():
    """U+202E makes 'Ravi Kumar' display as 'RaviramuK': a name could be made to look like someone else's."""
    c = session()
    tag = secrets.token_hex(3)
    upload(c, f"Ravi‮ Kumar‬ {tag},{dummy_phone()},en,1990-04-12,4321,12⁦ Test⁩ Street\n")
    got = next(x for x in c.get("/api/customers").json() if tag in x["name"])
    hidden = "‎‏‪‫‬‭‮⁦⁧⁨⁩"
    assert not any(ch in got["name"] + got["address"] for ch in hidden), repr(got["name"])
