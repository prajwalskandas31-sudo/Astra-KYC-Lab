"""Branch-issued Astra ID: a 4-digit number the bank gives each customer in person (slip or passbook stamp), never by
SMS. Astra asks for it when the birth date does not match, or on every call when the bank wants extra assurance, and
checks it against the record. The digits are never stored in the transcript, never shown back, never sent anywhere."""

import json

import pytest

from server import dialogue, workflows
from server.db import Customer, SessionLocal, StaffEvent
from server.prompts import LANGS, line
from tests.test_api import client

ID = "2468"
ME = {"name": "Astra Id Tester", "language": "en", "date_of_birth": "1990-01-15", "pan_last4": "4821",
      "address": "7 Temple Road, Mysuru", "astra_id": ID}   # made-up details
KEYS = ("astra_id_notice", "astra_id_ask", "astra_id_ask_extra", "astra_id_rephrase", "astra_id_wrong",
        "astra_id_ok", "astra_id_none")


def biz(mode, otp=False):
    return {"name": "Test Bank", "otp": otp, "helper_check": False, "astra_id": mode}


class Talk:
    def __init__(self, mode, customer=ME):
        self.c, self.b = dict(customer), biz(mode)
        self.s, self.first = dialogue.start(self.c, self.b)

    def say(self, *texts):
        for t in texts:
            self.s, self.utt, self.note = dialogue.handle(self.s, self.c, self.b, t)
        return self.utt


# ------------------------------------------------------------------ the conversation
def test_off_by_default_never_mentions_or_asks_for_it():
    t = Talk("off")
    assert "Astra ID" not in t.first["en"]
    t.say("yes", "15 February 1991")
    assert t.s["step"] == "pan"                       # the old way: PAN after a birth-date mismatch
    assert dialogue._cfg({"name": "x"})["astra_id"] == "off"
    assert dialogue._cfg({"name": "x", "astra_id": "sometimes"})["astra_id"] == "off"


def test_the_opening_says_an_astra_id_may_be_asked_and_that_it_is_not_an_otp():
    t = Talk("mismatch")
    assert "Astra ID" in t.first["en"] and "not a bank OTP" in t.first["en"]
    # the safety notice (never an OTP, PIN or password) is still there on every call
    assert t.first["en"].index("Astra ID") > 0 and "OTP" in t.first["en"]


def test_no_notice_for_a_customer_without_an_astra_id():
    t = Talk("always", {**ME, "astra_id": ""})
    assert "Astra ID" not in t.first["en"]


def test_birth_date_mismatch_asks_for_the_astra_id_and_a_match_passes():
    t = Talk("mismatch")
    out = t.say("yes", "15 February 1991")
    assert t.s["step"] == "astra_id" and "Astra ID" in out["en"]
    out = t.say("two four six eight")
    assert t.s["step"] == "confirm_name" and "matches" in out["en"]
    assert t.s["verification"] == "Passed (Astra ID, after DOB mismatch)"
    assert t.s["astra_id_check"]["status"] == "matched"
    assert ID not in json.dumps(t.s)                  # the digits are never kept in the call state
    assert ID not in out["en"]                        # nor read back


def test_wrong_once_asks_again_wrong_twice_hands_to_staff():
    t = Talk("mismatch")
    t.say("yes", "15 February 1991")
    out = t.say("1 2 3 4")
    assert t.s["step"] == "astra_id" and "does not match" in out["en"]
    t.say("9 9 9 9")
    assert t.s["ended"] and t.s["status"] == dialogue.STATUS_NEEDS_HUMAN
    assert t.s["verification"] == "Failed (Astra ID mismatch)"
    assert "1234" not in json.dumps(t.s) and "9999" not in json.dumps(t.s)


@pytest.mark.parametrize("said", ["I don't have it", "no", "I lost the slip", "मेरे पास नहीं है"])
def test_no_astra_id_at_hand_falls_back_to_pan_after_a_mismatch(said):
    t = Talk("mismatch")
    t.say("yes", "15 February 1991")
    out = t.say(said)
    assert t.s["step"] == "pan" and "PAN" in out["en"], (said, t.note)
    t.say("4 8 2 1")
    assert t.s["verification"].startswith("Passed (PAN")


def test_unclear_answer_is_asked_again_in_simpler_words():
    t = Talk("mismatch")
    t.say("yes", "15 February 1991")
    out = t.say("two four")
    assert t.s["step"] == "astra_id" and "one by one" in out["en"]


def test_always_mode_asks_after_a_birth_date_match_then_carries_on():
    t = Talk("always")
    out = t.say("yes", "15 January 1990")
    assert t.s["step"] == "astra_id" and "extra safety" in out["en"]
    t.say(ID)
    assert t.s["step"] == "confirm_name"
    assert t.s["verification"] == "Passed (date of birth + Astra ID)"


def test_always_mode_runs_the_sms_code_after_the_astra_id():
    c, b = dict(ME), biz("always", otp=True)
    s, _ = dialogue.start(c, b)
    for text in ("yes", "15 January 1990"):
        s, _, _ = dialogue.handle(s, c, b, text, otp_sender=lambda st: True)
    s, utt, _ = dialogue.handle(s, c, b, ID, otp_sender=lambda st: True)
    assert s["step"] == "otp" and "matches" in utt["en"]


def test_always_mode_without_the_id_at_hand_goes_to_staff():
    t = Talk("always")
    t.say("yes", "15 January 1990", "I don't have it")
    assert t.s["ended"] and t.s["status"] == dialogue.STATUS_NEEDS_HUMAN
    assert "Astra ID not given" in t.s["verification"]


def test_always_mode_without_an_id_on_record_is_not_asked_and_the_record_says_so():
    t = Talk("always", {**ME, "astra_id": None})
    t.say("yes", "15 January 1990")
    assert t.s["step"] == "confirm_name"
    assert t.s["verification"] == "Passed (date of birth; no Astra ID on record)"


def test_the_conversation_model_never_runs_at_the_astra_id_step():
    class Spy:
        called = False

        def converse(self, data):
            Spy.called = True
            return None

    c, b = dict(ME), biz("mismatch")
    s, _ = dialogue.start(c, b)
    for text in ("yes", "15 February 1991"):
        s, _, _ = dialogue.handle(s, c, b, text)
    s, _, _ = dialogue.handle(s, c, b, "what is this number you are asking about", model=Spy())
    assert not Spy.called and s["step"] == "astra_id"
    assert "astra_id" in dialogue.CODE_STEPS


@pytest.mark.parametrize("lang", LANGS)
def test_every_language_has_its_own_astra_id_lines(lang):
    for key in KEYS:
        out = line(key, lang)
        assert out["text"].strip() and out["en"].strip(), (lang, key)
        if lang != "en":
            assert out["text"] != line(key, "en")["text"], (lang, key)   # not the English fallback


def test_a_kannada_call_asks_in_kannada():
    t = Talk("mismatch", {**ME, "language": "kn"})
    out = t.say("ಹೌದು", "15 ಫೆಬ್ರವರಿ 1991")
    assert t.s["step"] == "astra_id" and "Astra ID" in out["text"] and out["text"] != out["en"]
    t.say("ಎರಡು ನಾಲ್ಕು ಆರು ಎಂಟು")
    assert t.s["astra_id_check"]["status"] == "matched"


# ------------------------------------------------------------------ workflows: on or off per flow
def _flow():
    g = {"nodes": [{"id": "t", "type": "trigger.manual", "x": 0, "y": 0, "config": {}},
                   {"id": "g", "type": "call.greet", "x": 0, "y": 0, "config": {}},
                   {"id": "a", "type": "call.verify_astra_id", "x": 0, "y": 0, "config": {}},
                   {"id": "ok", "type": "call.end", "x": 0, "y": 0, "config": {"status": dialogue.STATUS_COMPLETED}},
                   {"id": "no", "type": "call.handoff", "x": 0, "y": 0, "config": {}}],
         "edges": [{"from": "t", "port": "next", "to": "g"}, {"from": "g", "port": "next", "to": "a"},
                   {"from": "a", "port": "match", "to": "ok"}, {"from": "a", "port": "mismatch", "to": "no"}]}
    assert workflows.validate(g) == []
    return {"id": "wf-astra", "name": "Astra ID check", "graph": g}


def test_the_workflow_block_checks_the_id_and_takes_the_right_path():
    s, first = workflows.start(_flow(), dict(ME), biz("off"))
    assert s["step"] == "astra_id" and "Astra ID" in first["en"]
    s, _, note = workflows.handle(s, dict(ME), biz("off"), "1111")
    assert note == "Astra ID mismatch" and not s["ended"]
    s, _, note = workflows.handle(s, dict(ME), biz("off"), ID)
    assert s["ended"] and s["status"] == dialogue.STATUS_COMPLETED and note == "Astra ID matched"
    assert ID not in json.dumps(s)


def test_the_workflow_block_skips_customers_without_an_id():
    s, _ = workflows.start(_flow(), {**ME, "astra_id": ""}, biz("off"))
    assert s["ended"] and s["status"] == dialogue.STATUS_NEEDS_HUMAN
    assert s["astra_id_check"]["status"] == "not on record"


def test_the_block_is_offered_in_the_workflow_builder():
    b = workflows.BLOCKS["call.verify_astra_id"]
    assert b["ports"] == ["match", "mismatch"] and b["interactive"]


# ------------------------------------------------------------------ staff screens and the API
def _drop(*names):
    with SessionLocal() as db:   # names are encrypted columns: compare in Python
        for x in db.query(Customer).all():
            if x.name in names:
                db.delete(x)
        db.commit()


def _add(c, **extra):
    body = {"name": "Astra Id Api", "phone": "9000011122", "language": "en", "date_of_birth": "1990-01-15",
            "pan_last4": "4821", "address": "7 Temple Road, Mysuru", **extra}
    _drop(body["name"])   # re-runs: start from a clean customer
    return c.post("/api/customers", json=body)


def test_the_api_never_returns_the_astra_id_only_whether_one_is_set():
    c = client()
    r = _add(c, astra_id="24 68")
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["astra_id_set"] is True and "astra_id" not in out and ID not in json.dumps(out)
    listed = next(x for x in c.get("/api/customers").json() if x["id"] == out["id"])
    assert listed["astra_id_set"] is True and ID not in json.dumps(listed)
    with SessionLocal() as db:
        assert db.get(Customer, out["id"]).astra_id == ID          # stored (encrypted column) for the check


def test_a_bad_astra_id_is_refused():
    c = client()
    for bad in ("123", "12345", "12a4"):
        r = _add(c, astra_id=bad)
        assert r.status_code == 400 and "Astra ID must be exactly 4 digits" in r.json()["detail"], bad


def test_staff_set_and_remove_it_and_the_audit_log_never_holds_the_digits():
    c = client()
    cid = _add(c).json()["id"]
    r = c.patch(f"/api/customers/{cid}", json={"astra_id": "1357"})
    assert r.status_code == 200 and r.json()["astra_id_set"] is True
    r = c.patch(f"/api/customers/{cid}", json={"astra_id": ""})
    assert r.status_code == 200 and r.json()["astra_id_set"] is False
    assert c.patch(f"/api/customers/{cid}", json={"astra_id": "13"}).status_code == 400
    with SessionLocal() as db:
        ev = db.query(StaffEvent).filter(StaffEvent.action == "customer.astra_id", StaffEvent.target == cid).all()
        assert [e.detail for e in ev] == ["set", "removed"]
        assert not any("1357" in (e.detail or "") + (e.changes or "") for e in ev)


def test_csv_upload_takes_an_optional_astra_id_column():
    c = client()
    _drop("Csv Astra One", "Csv Astra Two")
    csv = ("name,phone,language,date_of_birth,pan_last4,address,astra_id\n"
           "Csv Astra One,9000011133,en,1990-01-15,4821,\"1 Road, Mysuru\",5678\n"
           "Csv Astra Two,9000011144,en,1990-01-15,4821,\"2 Road, Mysuru\",\n")
    r = c.post("/api/customers/upload", files={"file": ("a.csv", csv, "text/csv")}).json()
    assert r["added"] == 2, r
    got = {x["name"]: x["astra_id_set"] for x in c.get("/api/customers").json() if x["name"].startswith("Csv Astra")}
    assert got == {"Csv Astra One": True, "Csv Astra Two": False}


def test_a_live_call_keeps_the_spoken_id_out_of_the_transcript_and_record():
    c = client()
    cid_cust = _add(c, astra_id=ID).json()["id"]
    r = c.put("/api/secrets", json={"org_id": None, "values": {"ASTRA_ID_CHECK": "mismatch"}})
    assert r.status_code == 200, r.text
    try:
        call = c.post("/api/calls", json={"customer_id": cid_cust}).json()
        cid = call["call_id"]
        assert "Astra ID" in call["say"]["en"]
        for text in ("yes", "no, just me", "15 February 1991"):
            out = c.post(f"/api/calls/{cid}/turn", json={"text": text, "confidence": 0.9}).json()
        assert out["step"] == "astra_id"
        out = c.post(f"/api/calls/{cid}/turn", json={"text": "2 4 6 8", "confidence": 0.9}).json()
        assert out["step"] == "otp"           # SMS call code (on by default) still follows
        rec = c.get(f"/api/calls/{cid}").json()
        assert rec["verification"]["astra_id"] == "matched"
        assert "Astra ID" in rec["verification"]["result"]
        said = [t["text"] for t in rec["transcript"] if t["speaker"] == "customer" and t["step"] == "astra_id"]
        assert said == ["[Astra ID spoken: 4 digits, not stored]"]
        assert ID not in json.dumps(rec) and "2 4 6 8" not in json.dumps(rec)
        assert ID not in c.get(f"/api/calls/{cid}/download?format=txt").text
    finally:
        c.put("/api/secrets", json={"org_id": None, "values": {"ASTRA_ID_CHECK": ""}})


def test_the_setting_is_on_the_secrets_screen_with_its_three_choices():
    c = client()
    body = c.get("/api/secrets").json()
    f = next(f for g in body["groups"] for f in g["fields"] if f["name"] == "ASTRA_ID_CHECK")
    assert f["choices"] == ["off", "mismatch", "always"] and not f["secret"]
    assert c.put("/api/secrets", json={"org_id": None, "values": {"ASTRA_ID_CHECK": "sometimes"}}).status_code == 400
