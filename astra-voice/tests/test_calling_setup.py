"""An organisation sets up its account, then calls one customer or many: calling hours with a hard stop,
a dedicated calling number, Astra's own copy of the call audio, and Groq as the conversation model.
No real call is placed: Twilio is faked (conftest refuses any request to a paid telephony API)."""

import json
import secrets
from datetime import datetime, timedelta, timezone

import pytest

from server import hours, jobs, llm, recordings, settings, telephony
from server.db import Callback, Customer, SessionLocal
from tests.test_access import admin, invite_and_join, new_org, nine_digits

IST = timezone(timedelta(hours=5, minutes=30))
TOKEN = secrets.token_hex(16)   # a well-formed fake: the Secrets screen checks Twilio formats


def _sid(tag: str) -> str:
    """A well-formed fake Account SID, the same for the same tag within a run."""
    return SIDS.setdefault(tag, "AC" + secrets.token_hex(16))


SIDS: dict[str, str] = {}


def _secrets(c, values, org_id=None):
    r = c.put("/api/secrets", json={"org_id": org_id, "values": values})
    assert r.status_code == 200, r.text


def _add(c, name):
    r = c.post("/api/customers", json={"name": name, "phone": f"+91 9{nine_digits()}", "language": "en",
                                       "date_of_birth": "1985-05-05", "pan_last4": "4321",
                                       "address": "4 MG Road, Bengaluru 560001"})
    assert r.status_code == 200, r.text
    return r.json()["id"]


@pytest.fixture
def dialler(monkeypatch):
    """Every outbound dial, recorded with the account, caller ID and organisation it used."""
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://testserver")
    dialled = []

    def place(to, call_id):
        dialled.append({"to": to, "call_id": call_id, "sid": settings.get("TWILIO_ACCOUNT_SID"),
                        "from": telephony.calling_number(), "org": settings.current_org()})
        return True, f"CAfake{len(dialled)}"
    monkeypatch.setattr(telephony, "place_call", place)
    return dialled


def _our_callbacks(ids):
    with SessionLocal() as db:
        return {cb.customer_id: (cb.status, cb.created_by, cb.call_id)
                for cb in db.query(Callback).filter(Callback.customer_id.in_(ids)).all()}


# ------------------------------------------------------------------ the scenario: set up, then call one or many
def test_an_org_sets_up_then_calls_one_customer_and_queues_many(dialler):
    org = new_org()
    boss, boss_name, _ = invite_and_join(admin(), "org_admin", org)
    agent, agent_name, _ = invite_and_join(boss, "agent", org)
    ids = [_add(boss, f"Customer {i}") for i in range(3)]

    # before setup: no phone calling, and queueing says where to set it up
    assert boss.get("/api/config").json()["telephony"]["ready"] is False
    r = agent.post("/api/calls/queue", json={"customer_ids": ids})
    assert r.status_code == 400 and "Secrets" in r.json()["detail"]

    # the org admin adds their Twilio account and their details
    _secrets(boss, {"TELEPHONY_PROVIDER": "twilio", "TWILIO_ACCOUNT_SID": _sid("ACorgsetup"), "TWILIO_AUTH_TOKEN": TOKEN,
                    "TELEPHONY_FROM": "+15550002222"})
    r = boss.put("/api/org", json={"spoken_name": "Kaveri Finance", "contact_email": "ops@kaveri.example",
                                   "call_hours": ""})
    assert r.status_code == 200, r.text
    tel = agent.get("/api/config").json()["telephony"]
    assert tel["ready"] and tel["number"] == "+15550002222" and tel["hours"] == "00:00-23:59"

    # one customer: a real phone call straight from the Customers page, from the org's own account
    r = agent.post("/api/calls", json={"customer_id": ids[0], "channel": "phone"})
    assert r.status_code == 200, r.text
    assert dialler[-1]["sid"] == _sid("ACorgsetup") and dialler[-1]["from"] == "+15550002222"
    record = agent.get(f"/api/calls/{r.json()['call_id']}").json()
    assert "Kaveri Finance" in json.dumps(record)        # Astra introduces the organisation by its own name

    # many customers: queued, then dialled by the worker a few per round, under the agent's name
    r = agent.post("/api/calls/queue", json={"customer_ids": ids + [ids[0], "no-such-id"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["queued"] == 3 and [x["reason"] for x in body["skipped"]] == ["not found"]
    again = agent.post("/api/calls/queue", json={"customer_ids": ids[:1]}).json()
    assert again["queued"] == 0 and again["skipped"][0]["reason"].startswith("already queued")

    from server.main import new_call
    before = len(dialler)
    jobs.dial_due_callbacks(new_call, limit=2)
    first_round = [d for d in dialler[before:] if d["org"] == org]
    assert len(first_round) <= 2
    jobs.dial_due_callbacks(new_call, limit=50)
    ours = _our_callbacks(ids)
    assert all(st == "done" and by == agent_name and call for st, by, call in ours.values()), ours
    assert {d["to"] for d in dialler if d["org"] == org} >= {c.phone for c in _customers(ids)}
    assert all(d["sid"] == _sid("ACorgsetup") for d in dialler if d["org"] == org)

    # another organisation cannot queue this one's customers
    other, _, _ = invite_and_join(admin(), "org_admin", new_org())
    _secrets(other, {"TELEPHONY_PROVIDER": "twilio", "TWILIO_ACCOUNT_SID": _sid("ACother"), "TWILIO_AUTH_TOKEN": TOKEN,
                     "TELEPHONY_FROM": "+15550003333"})
    r = other.post("/api/calls/queue", json={"customer_ids": ids})
    assert r.json()["queued"] == 0 and {x["reason"] for x in r.json()["skipped"]} == {"not found"}


def _customers(ids):
    with SessionLocal() as db:
        out = [db.get(Customer, i) for i in ids]
        for c in out:
            db.expunge(c)
        return out


def test_queued_calls_can_be_scheduled_and_cancelled(dialler, monkeypatch):
    monkeypatch.setenv("CALL_WINDOW", "09:00-18:00")
    org = new_org()
    boss, _, _ = invite_and_join(admin(), "org_admin", org)
    _secrets(boss, {"TELEPHONY_PROVIDER": "twilio", "TWILIO_ACCOUNT_SID": _sid("ACsched"), "TWILIO_AUTH_TOKEN": TOKEN,
                    "TELEPHONY_FROM": "+15550004444"})
    ids = [_add(boss, f"Later {i}") for i in range(2)]
    tomorrow_7pm = (datetime.now(IST) + timedelta(days=1)).replace(hour=19, minute=0, second=0, microsecond=0)
    r = boss.post("/api/calls/queue", json={"customer_ids": ids, "at": tomorrow_7pm.isoformat()})
    assert r.status_code == 200, r.text
    due = datetime.fromisoformat(r.json()["calls"][0]["due_at"]).astimezone(IST)
    assert (due.date(), due.hour, due.minute) == ((tomorrow_7pm + timedelta(days=1)).date(), 9, 0)   # after the stop
    assert all(x["moved_to_hours"] for x in r.json()["calls"])
    far = boss.post("/api/calls/queue", json={"customer_ids": ids, "at": (datetime.now(IST) + timedelta(days=40)).isoformat()})
    assert far.status_code == 400
    assert boss.post("/api/calls/queue/cancel", json={"customer_ids": ids}).json()["cancelled"] == 2
    assert {st for st, _, _ in _our_callbacks(ids).values()} == {"cancelled"}


# ------------------------------------------------------------------ calling hours and the hard stop
def test_calling_hours_have_a_hard_stop(monkeypatch):
    monkeypatch.setenv("CALL_WINDOW", "09:00-18:00")
    at = lambda h, m=0: datetime(2026, 12, 14, h, m, tzinfo=IST)   # noqa: E731
    assert hours.can_start(at(9)) and hours.can_start(at(17, 57))
    assert not hours.can_start(at(17, 59))       # too close to the stop for a call to fit
    assert not hours.is_open(at(18)) and not hours.is_open(at(8, 59))
    assert hours.seconds_left(at(17, 30)) == 30 * 60
    nxt = hours.next_open(at(18, 0).astimezone(timezone.utc)).astimezone(IST)
    assert (nxt.day, nxt.hour) == (15, 9)


def test_org_hours_stay_inside_the_platform_hours(monkeypatch):
    monkeypatch.setenv("CALL_WINDOW", "09:00-18:00")
    org = new_org()
    boss, _, _ = invite_and_join(admin(), "org_admin", org)
    agent, _, _ = invite_and_join(boss, "agent", org)
    assert boss.put("/api/org", json={"call_hours": "08:00-18:00"}).status_code == 400
    assert boss.put("/api/org", json={"call_hours": "10:00-09:00"}).status_code == 400
    r = boss.put("/api/org", json={"call_hours": "10:00-16:30"})
    assert r.status_code == 200 and r.json()["hours"] == "10:00-16:30"
    hours.invalidate()
    assert hours.window(org) == hours.parse("10:00-16:30")
    assert agent.put("/api/org", json={"call_hours": ""}).status_code == 403   # org admins only
    assert agent.get("/api/org").status_code == 403


def test_no_call_is_placed_after_the_stop_and_live_calls_get_a_time_limit(monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://testserver")
    monkeypatch.setenv("TELEPHONY_PROVIDER", "twilio")
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", _sid("ACplatform"))
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", TOKEN)
    monkeypatch.setenv("TELEPHONY_FROM", "+15550005555")
    sent = []

    class Ok:
        status_code = 201

        def json(self):
            return {"sid": "CA" + "0" * 32}
    monkeypatch.setattr(telephony.httpx, "post", lambda url, data=None, **k: sent.append(data) or Ok())
    settings.set_org(None)    # the platform's account (the worker in earlier tests set an organisation here)
    monkeypatch.setattr(hours, "seconds_left", lambda now=None, org_id=None: 1800)
    assert telephony.place_call("9845011223", "abc123def456")[0]
    assert sent[-1]["TimeLimit"] == "1800" and sent[-1]["From"] == "+15550005555"   # Twilio ends it at the stop
    monkeypatch.setattr(hours, "seconds_left", lambda now=None, org_id=None: 30)
    assert telephony.place_call("9845011223", "abc123def456") == (False, "outside calling hours")
    assert len(sent) == 1


def test_the_worker_holds_queued_calls_outside_hours(dialler, monkeypatch):
    org = new_org()
    boss, _, _ = invite_and_join(admin(), "org_admin", org)
    _secrets(boss, {"TELEPHONY_PROVIDER": "twilio", "TWILIO_ACCOUNT_SID": _sid("ACclosed"), "TWILIO_AUTH_TOKEN": TOKEN,
                    "TELEPHONY_FROM": "+15550006666"})
    cid = _add(boss, "After hours")
    assert boss.post("/api/calls/queue", json={"customer_ids": [cid]}).json()["queued"] == 1
    monkeypatch.setattr(hours, "can_start", lambda now=None, org_id=None: org_id != org)   # this org is closed
    r = boss.post("/api/calls", json={"customer_id": cid, "channel": "phone"})
    assert r.status_code == 409 and "Queue the call" in r.json()["detail"]
    from server.main import new_call
    jobs.dial_due_callbacks(new_call, limit=50)
    assert not [d for d in dialler if d["org"] == org]
    assert _our_callbacks([cid])[cid][0] == "scheduled"     # still waiting, for the next opening


# ------------------------------------------------------------------ a dedicated calling number
@pytest.fixture
def platform_twilio(monkeypatch):
    monkeypatch.setenv("TELEPHONY_PROVIDER", "twilio")
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", _sid("ACplatform"))
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", TOKEN)
    monkeypatch.setenv("TELEPHONY_FROM", "+15550007777")


def test_an_org_requests_its_own_number_and_only_it_calls_their_customers(platform_twilio, dialler):
    org = new_org()
    boss, _, _ = invite_and_join(admin(), "org_admin", org)
    a = admin()
    page = boss.get("/api/org").json()
    assert page["calling_number"] is None and page["number_in_use"] == "+15550007777"   # the shared number for now
    r = boss.post("/api/org/number-requests", json={"kind": "local", "area": "Bengaluru (080)", "note": "for KYC"})
    assert r.status_code == 200 and r.json()["requests"][0]["status"] == "pending"
    assert boss.post("/api/org/number-requests", json={"kind": "local"}).status_code == 409   # one at a time
    req = next(x for x in a.get("/api/org").json()["requests"] if x["org_id"] == org and x["status"] == "pending")
    assert boss.post(f"/api/number-requests/{req['id']}/assign", json={"number": "+918045670001"}).status_code == 403
    assert a.post(f"/api/number-requests/{req['id']}/assign", json={"number": "+15550007777"}).status_code == 409  # shared
    assert a.post(f"/api/number-requests/{req['id']}/assign", json={"number": "080 4567"}).status_code == 400
    number = "+9180" + str(secrets.randbelow(10 ** 8)).zfill(8)
    r = a.post(f"/api/number-requests/{req['id']}/assign", json={"number": number})
    assert r.status_code == 200 and r.json()["status"] == "assigned"

    page = boss.get("/api/org").json()
    assert page["calling_number"] == number and page["number_in_use"] == number
    cid = _add(boss, "Dedicated")
    assert boss.post("/api/calls", json={"customer_id": cid, "channel": "phone"}).status_code == 200
    assert dialler[-1]["from"] == number and dialler[-1]["sid"] == _sid("ACplatform")

    # nobody else can have it: not another org's dedicated number, nor another org's own account number
    other = new_org()
    assert a.put(f"/api/orgs/{other}/calling-number", json={"number": number}).status_code == 409
    other_boss, _, _ = invite_and_join(a, "org_admin", other)
    assert other_boss.put("/api/secrets", json={"values": {"TELEPHONY_FROM": number}}).status_code == 409
    with settings.use_org(other):
        assert telephony.calling_number() == "+15550007777"   # other organisations keep the shared number

    # a customer calling the dedicated number is matched only within that organisation
    from server.main import _customer_by_phone
    with SessionLocal() as db:
        cust = db.get(Customer, cid)
        assert _customer_by_phone(db, cust.phone, number).id == cid
        dup = Customer(name="Same number elsewhere", language="en", date_of_birth="1980-01-01", pan_last4="1111",
                       address="x", purpose="KYC", status="Pending", org_id=other)
        dup.set_phone(cust.phone)
        db.add(dup)
        db.commit()
        assert _customer_by_phone(db, cust.phone, number).id == cid     # the dedicated number decides
        assert _customer_by_phone(db, cust.phone, "+15550007777") is None   # shared number: ambiguous, nobody
        db.delete(dup)
        db.commit()

    # releasing it goes back to the shared number
    assert a.put(f"/api/orgs/{org}/calling-number", json={"number": ""}).status_code == 200
    with settings.use_org(org):
        assert telephony.calling_number() == "+15550007777"


# ------------------------------------------------------------------ the call audio is kept by Astra
def test_recordings_are_stored_encrypted_and_deleted_with_the_customer(dialler, monkeypatch):
    org = new_org()
    boss, _, _ = invite_and_join(admin(), "org_admin", org)
    _secrets(boss, {"TELEPHONY_PROVIDER": "twilio", "TWILIO_ACCOUNT_SID": _sid("ACaudio"), "TWILIO_AUTH_TOKEN": TOKEN,
                    "TELEPHONY_FROM": "+15550008888"})
    cid = _add(boss, "Recorded")
    call_id = boss.post("/api/calls", json={"customer_id": cid, "channel": "phone"}).json()["call_id"]
    audio = b"ID3" + secrets.token_bytes(2048)
    fetched = []
    monkeypatch.setattr(telephony, "fetch_recording", lambda sid: fetched.append(sid) or (audio, "audio/mpeg"))
    import threading
    import types
    import server.main as m
    # run the download now, not in the background (only main's own hand-off, never the test client's threads)
    monkeypatch.setattr(m, "threading", types.SimpleNamespace(Thread=_Inline, Lock=threading.Lock))
    from fastapi.testclient import TestClient
    from server.main import app
    from tests.test_scenarios import twilio_sign

    def hook(raw, path, params):
        sig = twilio_sign(f"http://testserver{path}", params, TOKEN)
        return raw.post(path, data=params, headers={"x-twilio-signature": sig})
    rec = {"RecordingSid": "RE" + "b" * 32, "RecordingStatus": "completed", "RecordingDuration": "63"}
    q = f"call_id={call_id}&t={telephony.call_token(call_id)}"
    assert hook(TestClient(app), f"/api/telephony/twilio/recording?{q}", rec).status_code == 200

    assert recordings.has(call_id)
    raw = recordings._path(call_id).read_bytes()
    assert audio not in raw and audio[:64] not in raw          # encrypted at rest
    assert boss.get(f"/api/calls/{call_id}").json()["recording"] == {"seconds": 63, "stored": True}
    played = boss.get(f"/api/calls/{call_id}/recording")
    assert played.status_code == 200 and played.content == audio and len(fetched) == 1   # served from Astra's copy

    assert boss.delete(f"/api/customers/{cid}").status_code == 200
    assert not recordings.has(call_id)


class _Inline:
    def __init__(self, target=None, args=(), kwargs=None, daemon=None, **_):
        self.target, self.args, self.kwargs = target, args, kwargs or {}

    def start(self):
        self.target(*self.args, **self.kwargs)


def test_a_moved_or_swapped_recording_file_is_refused():
    recordings.save("callaaaaaaaa", b"ID3audio")
    blob = recordings._path("callaaaaaaaa").read_bytes()
    recordings._path("callbbbbbbbb").write_bytes(blob)
    assert recordings.load("callaaaaaaaa") == b"ID3audio"
    assert recordings.load("callbbbbbbbb") is None            # the call id is bound into the encryption
    with pytest.raises(ValueError):
        recordings.save("../escape", b"x")
    for c in ("callaaaaaaaa", "callbbbbbbbb"):
        recordings.delete(c)


# ------------------------------------------------------------------ Groq as the conversation model
def test_groq_can_be_chosen_on_the_secrets_screen(monkeypatch):
    key = "test" + secrets.token_hex(8)
    org = new_org()
    boss, _, _ = invite_and_join(admin(), "org_admin", org)
    _secrets(boss, {"ASTRA_LLM": "groq", "GROQ_API_KEY": key})
    with settings.use_org(org):
        st = llm.status()
        assert st["active"] and st["provider"] == "groq" and st["model"] == "openai/gpt-oss-120b"
        brain = llm.current("Test Bank")
        assert isinstance(brain, llm.OpenAIBrain) and brain.url == "https://api.groq.com/openai/v1/chat/completions"
        assert brain.extra["reasoning_effort"] == "low"
        sent = []

        class R:
            status_code = 200

            def json(self):
                return {"choices": [{"message": {"content": json.dumps({
                    "intent": "side_reply", "reply": "Yes, I am the bank's assistant.", "reply_roman": "Yes",
                    "reply_en": "Yes, I am the bank's assistant.", "asks_to_continue": True, "mood": "calm"})}}]}
        brain.http.post = lambda url, json: sent.append(json) or R()
        assert brain.converse({"lang": "en", "said": "who is this"})["intent"] == "side_reply"
        assert sent[0]["model"] == "openai/gpt-oss-120b" and sent[0]["reasoning_effort"] == "low"
    assert key not in json.dumps(boss.get("/api/secrets").json())   # masked like every other key
    assert llm.status()["provider"] != "groq"                        # the platform is unchanged


# ------------------------------------------------------------------ the Call queue page: edit, reorder, delete, retry
def test_queued_calls_can_be_edited_reordered_deleted_and_retried(dialler):
    org = new_org()
    boss, _, _ = invite_and_join(admin(), "org_admin", org)
    auditor, _, _ = invite_and_join(boss, "auditor", org)
    _secrets(boss, {"TELEPHONY_PROVIDER": "twilio", "TWILIO_ACCOUNT_SID": _sid("ACqueue"), "TWILIO_AUTH_TOKEN": TOKEN,
                    "TELEPHONY_FROM": "+15550009999"})
    ids = [_add(boss, f"Queue {i}") for i in range(3)]
    at = (datetime.now(IST) + timedelta(days=1)).replace(hour=11, minute=0, second=0, microsecond=0)
    assert boss.post("/api/calls/queue", json={"customer_ids": ids, "at": at.isoformat()}).json()["queued"] == 3
    q = boss.get("/api/queue").json()
    mine = [x for x in q["waiting"] if x["customer"]["id"] in ids]
    assert len(mine) == 3 and q["can_edit"]
    order = [x["id"] for x in mine][::-1]
    assert boss.post("/api/queue/order", json={"ids": order}).status_code == 200
    after = [x["id"] for x in boss.get("/api/queue").json()["waiting"] if x["customer"]["id"] in ids]
    assert after == order                                     # dialled in the new order
    later = (at + timedelta(hours=2)).isoformat()
    r = boss.patch(f"/api/queue/{order[0]}", json={"due_at": later})
    assert r.status_code == 200 and datetime.fromisoformat(r.json()["due_at"]).astimezone(IST).hour == 13
    assert boss.post(f"/api/queue/{order[2]}/next").json()["id"] == order[2]
    assert boss.delete(f"/api/queue/{order[1]}").status_code == 200
    assert boss.delete(f"/api/queue/{order[1]}").status_code == 409
    assert boss.post(f"/api/queue/{order[1]}/retry").json()["status"] == "scheduled"
    assert auditor.get("/api/queue").status_code == 403 or not auditor.get("/api/queue").json()["can_edit"]
    other, _, _ = invite_and_join(admin(), "org_admin", new_org())
    assert other.delete(f"/api/queue/{order[0]}").status_code == 404     # another organisation's queue is not visible
    actions = [e["action"] for e in boss.get("/api/admin/events?action=queue.&days=1").json()]
    assert {"queue.reordered", "queue.edited", "queue.call_next", "queue.deleted", "queue.retry"} <= set(actions)


# ------------------------------------------------------------------ audit log: every change, sign-in and sign-out
def test_every_change_and_sign_out_is_in_the_audit_log_with_old_and_new_values():
    org = new_org()
    boss, boss_name, _ = invite_and_join(admin(), "org_admin", org)
    cid = _add(boss, "Audit Person")
    r = boss.patch(f"/api/customers/{cid}", json={"address": "9 Brigade Road, Bengaluru 560025", "purpose": "Re-KYC"})
    assert r.status_code == 200, r.text
    assert boss.get(f"/api/customers/{cid}/calls").json() == []
    ev = boss.get("/api/admin/events?days=1&limit=200").json()
    edit = next(e for e in ev if e["action"] == "customer.edited" and e["target"] == cid)
    assert edit["changes"]["address"] == ["4 MG Road, Bengaluru 560001", "9 Brigade Road, Bengaluru 560025"]
    assert "Brigade" not in (edit["detail"] or "")                       # values only in the encrypted part
    http = [e for e in ev if e["action"].startswith("http.") and e["user"] == boss_name]
    assert any(e["target"] == f"/api/customers/{cid}" and e["action"] == "http.patch" for e in http)
    assert any(e["target"] == f"/api/customers/{cid}/calls" and e["action"] == "http.get" for e in http)  # sensitive read
    csv_text = boss.get("/api/admin/events.csv?days=1").text
    assert "customer.edited" in csv_text and csv_text.startswith("id,")
    assert boss.post("/api/auth/logout").status_code == 200
    ev = admin().get(f"/api/admin/events?user={boss_name}&days=1").json()
    assert any(e["action"] == "auth.logout" for e in ev) and any(e["action"] == "auth.login" for e in ev)
    # erasing the customer keeps the fact of the edit but drops the old and new values
    a = admin()
    assert a.delete(f"/api/customers/{cid}").status_code == 200
    edit = next(e for e in a.get("/api/admin/events?action=customer.edited&days=1").json() if e["target"] == cid)
    assert edit["changes"] is None
