"""A call the phone provider refuses: "Dial failed" with the reason, never "No answer", and retried only when the
provider was down or busy. A set-up problem (wrong key, number not on the account, India not allowed) is not
retried: it would fail the same way every time until a person fixes it."""

from datetime import datetime, timedelta, timezone

import pytest

from server import dialogue, jobs, telephony
from server.db import Callback, Customer, SessionLocal
from server.main import new_call
from tests.test_breakit import session
from tests.test_breakit2 import new_customer
from tests.test_scenarios import fake_twilio  # noqa: F401  (fixture)

pytestmark = pytest.mark.usefixtures("leave_no_trace")

SETUP = telephony.DialFailure("Twilio HTTP 400 (error 21215): Geo Permission configuration is not permitting call",
                              retry=False)
OUTAGE = telephony.DialFailure("Twilio HTTP 503: Service unavailable", retry=True)


def _refuse(monkeypatch, reason):
    monkeypatch.setattr(telephony, "place_call", lambda to, call_id: (False, reason))


def _pending_callbacks(customer_id):
    with SessionLocal() as db:
        return db.query(Callback).filter(Callback.customer_id == customer_id, Callback.status == "scheduled").count()


def test_set_up_problem_shows_dial_failed_with_the_reason_and_is_not_retried(fake_twilio, monkeypatch):
    c = session()
    cust = new_customer(c)
    _refuse(monkeypatch, SETUP)
    r = c.post("/api/calls", json={"customer_id": cust["id"], "channel": "phone"})
    assert r.status_code == 502 and "21215" in r.json()["detail"]
    rec = next(x for x in c.get("/api/customers").json() if x["id"] == cust["id"])
    assert rec["status"] == dialogue.STATUS_DIAL_FAILED        # not "No answer": nobody was rung
    assert _pending_callbacks(cust["id"]) == 0                   # and no "Retry 1:00 pm" that would fail again


def test_provider_outage_shows_dial_failed_and_is_retried(fake_twilio, monkeypatch):
    c = session()
    cust = new_customer(c)
    _refuse(monkeypatch, OUTAGE)
    assert c.post("/api/calls", json={"customer_id": cust["id"], "channel": "phone"}).status_code == 502
    rec = next(x for x in c.get("/api/customers").json() if x["id"] == cust["id"])
    assert rec["status"] == dialogue.STATUS_DIAL_FAILED
    with SessionLocal() as db:
        cb = db.query(Callback).filter(Callback.customer_id == cust["id"], Callback.status == "scheduled").one()
        assert cb.source == "dial_failed"


def test_the_call_record_keeps_the_reason(fake_twilio, monkeypatch):
    c = session()
    cust = new_customer(c)
    _refuse(monkeypatch, SETUP)
    c.post("/api/calls", json={"customer_id": cust["id"], "channel": "phone"})
    with SessionLocal() as db:
        call = db.get(Customer, cust["id"]).calls[-1]
        assert call.status == "Dial failed" and "21215" in call.state["ended_reason"]
        assert call.state["dial_retry"] is False


@pytest.mark.parametrize("reason,retried", [(SETUP, False), (OUTAGE, True)])
def test_callback_worker_stops_on_a_set_up_problem(fake_twilio, monkeypatch, reason, retried):
    c = session()
    cust = new_customer(c)
    with SessionLocal() as db:
        db.add(Callback(customer_id=cust["id"], source="no_answer",
                        due_at=datetime.now(timezone.utc) - timedelta(minutes=5)))
        db.commit()
    _refuse(monkeypatch, reason)
    jobs.dial_due_callbacks(new_call)
    with SessionLocal() as db:
        cb = db.query(Callback).filter(Callback.customer_id == cust["id"]).one()
        assert cb.status == ("scheduled" if retried else "failed") and cb.last_error == str(reason)
        call = db.get(Customer, cust["id"]).calls[-1]
        assert call.status == "Dial failed"
