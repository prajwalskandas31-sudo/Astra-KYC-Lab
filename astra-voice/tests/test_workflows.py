"""Workflow builder (server/workflows.py), the form designer and the dashboard."""

import copy
from datetime import datetime, timezone
from pathlib import Path

import pytest

from server import jobs, workflows
from server.db import Callback, Customer, SessionLocal, Workflow, init_db
from server.main import workflow_schedules
from tests.test_api import client

FIX = Path(__file__).parent / "fixtures"


def graph(*nodes, edges=()):
    return {"nodes": [{"id": i, "type": t, "x": 0, "y": 0, "config": c} for i, t, c in nodes],
            "edges": [{"from": a, "port": p, "to": b} for a, p, b in edges]}


def make(c, name, template=None, g=None):
    wf = c.post("/api/workflows", json={"name": name, "template": template}).json()
    if g is not None:
        r = c.put(f"/api/workflows/{wf['id']}", json={"name": name, "graph": g})
        assert r.status_code == 200, r.text
        wf = r.json()
    return wf


def customer(c, name):
    return next(x for x in c.get("/api/customers").json() if x["name"] == name)


def talk(c, cid, *lines):
    r = None
    for t in lines:
        r = c.post(f"/api/calls/{cid}/turn", json={"text": t, "confidence": 0.9}).json()
    return r


@pytest.fixture(autouse=True)
def _clean():
    init_db()
    yield
    with SessionLocal() as db:   # tests must not leave switched-on triggers behind
        db.query(Workflow).delete()
        db.query(Callback).filter(Callback.flow.like("flow:%")).delete(synchronize_session=False)
        db.commit()


# ------------------------------------------------------------------ validation
def test_templates_are_valid_and_catalog_is_complete():
    for key, t in workflows.TEMPLATES.items():
        assert workflows.validate(t["graph"]) == [], key
    for k, b in workflows.BLOCKS.items():
        assert b["group"] in ("trigger", "call", "action", "event") and b["label"] and "ports" in b


def test_validation_catches_mistakes():
    assert "Add a trigger" in workflows.validate(graph(("a", "call.greet", {})))[0]
    loop = graph(("t", "trigger.manual", {}), ("q", "call.ask_yes_no", {"text": {"en": "Ok?"}}),
                 edges=[("t", "next", "q"), ("q", "yes", "q")])
    assert any("loop" in e for e in workflows.validate(loop))
    hook = graph(("t", "trigger.manual", {}), ("g", "call.greet", {}), ("w", "action.webhook", {"url": "https://127.0.0.1/x"}),
                 edges=[("t", "next", "g"), ("g", "next", "w")])
    assert any("public https" in e for e in workflows.validate(hook))
    after = graph(("t", "trigger.manual", {}), ("g", "call.greet", {}), ("ev", "event.call_ended", {}),
                  ("s", "call.say", {"text": "hi"}), edges=[("t", "next", "g"), ("ev", "completed", "s")])
    assert any("only actions" in e for e in workflows.validate(after))
    empty_say = graph(("t", "trigger.manual", {}), ("s", "call.say", {"text": {"en": " "}}), edges=[("t", "next", "s")])
    assert any("type what Astra should say" in e for e in workflows.validate(empty_say))
    assert workflows.validate(graph(("t", "trigger.manual", {}), ("x", "nope", {})))[0].startswith("Unknown block")


@pytest.mark.parametrize("host,blocked", [("localhost", True), ("10.0.0.5", True), ("169.254.169.254", True),
                                          ("[::1]", True), ("db.internal", True), ("crm.example.com", False), ("8.8.8.8", False)])
def test_webhook_hosts(host, blocked):
    assert workflows.blocked_host(host) is blocked


def test_send_webhook_refuses_private_targets():
    assert jobs.send_webhook("https://localhost/hook", {}) is False
    assert jobs.send_webhook("http://example.com/hook", {}) is False


# ------------------------------------------------------------------ calls driven by a workflow
def test_kyc_template_call_end_to_end():
    c = client()
    wf = make(c, "KYC test", "kyc")
    cust = customer(c, "Priya Nair")
    r = c.post("/api/calls", json={"customer_id": cust["id"], "flow": f"flow:{wf['id']}"}).json()
    cid = r["call_id"]
    assert r["step"] == "consent" and "Astra" in r["say"]["en"] and "recorded" in r["say"]["en"]
    r = talk(c, cid, "yes")
    assert r["step"] == "dob"
    r = talk(c, cid, "2 December 1992")
    assert r["step"] == "confirm_name" and "matches" in r["say"]["en"]
    r = talk(c, cid, "yes", "No, it is 21 MG Road, Bengaluru")
    assert r["ended"] and r["status"] == "Completed", r
    rec = c.get(f"/api/calls/{cid}").json()
    assert rec["workflow"]["name"] == "KYC test" and "Check date of birth" in rec["workflow"]["steps"]
    assert rec["consent"]["given"] and rec["verification"]["result"] == "Passed (date of birth)"
    assert rec["fields"]["address"]["corrected_to"] == "21 MG Road, Bengaluru"
    assert any(x["call_id"] == cid and x["kind"] == "correction" for x in c.get("/api/reviews").json())
    assert customer(c, "Priya Nair")["last_call"]["workflow"] == "KYC test"
    assert c.get(f"/api/workflows/{wf['id']}").json()["calls"] == 1


def test_dob_mismatch_goes_to_pan_then_handoff_and_after_call_callback():
    c = client()
    wf = make(c, "KYC mismatch", "kyc")
    cust = customer(c, "Arjun Mehta")
    cid = c.post("/api/calls", json={"customer_id": cust["id"], "flow": f"flow:{wf['id']}"}).json()["call_id"]
    r = talk(c, cid, "yes", "1 January 2000")
    assert r["step"] == "pan" and "does not match" in r["say"]["en"]
    r = talk(c, cid, "1 2 3 4")
    assert r["ended"] and r["status"] == "Needs human"
    with SessionLocal() as db:   # 'When the call ends' -> not completed -> Call again later (120 min)
        cbs = db.query(Callback).filter(Callback.flow == f"flow:{wf['id']}", Callback.customer_id == cust["id"]).all()
        assert len(cbs) == 1 and cbs[0].source == "workflow"


def test_stop_human_language_and_silence_work_on_every_block():
    c = client()
    wf = make(c, "Generic", "kyc")
    cust = customer(c, "Priya Nair")
    start = lambda: c.post("/api/calls", json={"customer_id": cust["id"], "flow": f"flow:{wf['id']}"}).json()["call_id"]
    cid = start()
    r = talk(c, cid, "speak in Hindi")
    assert r["lang"] == "hi" and r["step"] == "consent"
    r = talk(c, cid, "stop the call")
    assert r["ended"] and r["status"] == "Refused"
    cid = start()
    r = talk(c, cid, "yes", "I want to talk to a person")
    assert r["ended"] and r["status"] == "Needs human"
    cid = start()
    for _ in range(3):
        r = c.post(f"/api/calls/{cid}/turn", json={"silence": True}).json()
    assert r["ended"] and r["status"] == "No answer"


def test_custom_questions_answers_and_status_override():
    c = client()
    wf = make(c, "EMI", "emi")
    cust = customer(c, "Priya Nair")
    cid = c.post("/api/calls", json={"customer_id": cust["id"], "flow": f"flow:{wf['id']}", "language": "en"}).json()["call_id"]
    r = talk(c, cid, "yes", "2 December 1992")
    assert "EMI" in r["say"]["en"] and "on time" in r["say"]["en"]
    r = talk(c, cid, "no")
    assert "which date" in r["say"]["en"]
    r = talk(c, cid, "the 20th of this month")
    assert r["ended"] and r["status"] == "Completed" and "Priya" in r["say"]["en"]
    rec = c.get(f"/api/calls/{cid}").json()
    assert rec["workflow"]["answers"] == {"can_pay": "no", "pay_date": "the 20th of this month"}
    assert customer(c, "Priya Nair")["status"] == "Needs human"   # 'Set customer status' wins


def test_custom_text_in_the_callers_language_with_english_fallback():
    c = client()
    g = graph(("t", "trigger.manual", {}),
              ("s", "call.say", {"text": {"en": "Hello {first_name} from {business}. {nope}", "kn": "ನಮಸ್ಕಾರ {first_name}"}}),
              ("q", "call.ask_yes_no", {"text": {"en": "Is that fine?"}}),
              edges=[("t", "next", "s"), ("s", "next", "q")])
    wf = make(c, "Lang", g=g)
    ramesh = customer(c, "Ramesh Kumar")
    r = c.post("/api/calls", json={"customer_id": ramesh["id"], "flow": f"flow:{wf['id']}"}).json()
    assert r["lang"] == "kn" and r["say"]["text"].startswith("ನಮಸ್ಕಾರ Ramesh") and "Is that fine?" in r["say"]["text"]
    assert "Hello Ramesh from Astra Finance. {nope}" in r["say"]["en"]
    r = talk(c, r["call_id"], "ಹೌದು")
    assert r["ended"] and r["status"] == "Completed"   # ran off the end: polite goodbye


def test_handover_to_full_kyc_script():
    c = client()
    g = graph(("t", "trigger.manual", {}), ("s", "call.say", {"text": "Quick update first."}), ("k", "call.kyc_standard", {}),
              edges=[("t", "next", "s"), ("s", "next", "k")])
    wf = make(c, "Handover", g=g)
    cust = customer(c, "Priya Nair")
    r = c.post("/api/calls", json={"customer_id": cust["id"], "flow": f"flow:{wf['id']}"}).json()
    assert r["say"]["en"].startswith("Quick update first.") and r["step"] == "consent"
    rec = c.get(f"/api/calls/{r['call_id']}").json()
    assert rec["flow"] == "kyc" and rec["workflow"]["name"] == "Handover"
    assert talk(c, r["call_id"], "yes")["step"] in ("helper_check", "dob")


def test_drafts_with_problems_cannot_run_or_be_switched_on():
    c = client()
    wf = make(c, "Draft")   # only a trigger
    assert wf["problems"]
    cust = customer(c, "Priya Nair")
    assert c.post("/api/calls", json={"customer_id": cust["id"], "flow": f"flow:{wf['id']}"}).status_code == 400
    assert c.post(f"/api/workflows/{wf['id']}/active", json={"active": True}).status_code == 400
    assert c.post("/api/calls", json={"customer_id": cust["id"], "flow": "flow:missing"}).status_code == 404
    assert c.post("/api/calls", json={"customer_id": cust["id"], "flow": "weird"}).status_code == 400


def test_only_admins_edit_workflows():
    admin = client()
    admin.post("/api/users", json={"username": "wf-agent", "password": "agent-password-123", "role": "agent"})
    agent = client("wf-agent", "agent-password-123")
    assert agent.get("/api/workflows").status_code == 200
    assert agent.post("/api/workflows", json={"name": "x"}).status_code == 403


# ------------------------------------------------------------------ triggers
def test_one_switched_on_workflow_per_automatic_trigger_and_csv_queues_calls():
    c = client()
    a, b = make(c, "A", "kyc"), make(c, "B", "kyc")     # both start on CSV upload
    assert c.post(f"/api/workflows/{a['id']}/active", json={"active": True}).status_code == 200
    r = c.post(f"/api/workflows/{b['id']}/active", json={"active": True})
    assert r.status_code == 409 and "'A'" in r.json()["detail"]
    csv = b"name,phone,language,date_of_birth,pan_last4,address\nNew Person,+91 70000 20002,en,1990-01-01,1111,1 Road, Pune\n"
    r = c.post("/api/customers/upload", files={"file": ("c.csv", csv, "text/csv")}).json()
    assert r["added"] == 1 and r["queued"] == 1 and r["workflow"] == "A"
    # switched on = must stay valid when saved
    bad = copy.deepcopy(c.get(f"/api/workflows/{a['id']}").json()["graph"])
    bad["edges"] = []
    assert c.put(f"/api/workflows/{a['id']}", json={"name": "A", "graph": bad}).status_code == 400


def test_missed_call_trigger_rings_back_with_the_workflow():
    c = client()
    wf = make(c, "Re-KYC", "rekyc")
    assert c.post(f"/api/workflows/{wf['id']}/active", json={"active": True}).status_code == 200
    r = c.post("/api/telephony/missed-call?key=hook-secret", data={"From": "+919886012121"})
    assert r.status_code == 200
    with SessionLocal() as db:
        assert db.query(Callback).filter(Callback.flow == f"flow:{wf['id']}", Callback.source == "missed_call").count() == 1


def test_daily_schedule_runs_once_per_day():
    c = client()
    wf = make(c, "EMI daily", "emi")
    assert c.post(f"/api/workflows/{wf['id']}/active", json={"active": True}).status_code == 200
    monday_1030_ist = datetime(2026, 12, 7, 5, 0, tzinfo=timezone.utc)
    early = datetime(2026, 12, 7, 3, 0, tzinfo=timezone.utc)   # 08:30 IST: before 10:00
    assert workflow_schedules(early) == 0
    n = workflow_schedules(monday_1030_ist)
    with SessionLocal() as db:
        pending = db.query(Customer).filter(Customer.status == "Pending", Customer.id != "guest",
                                             Customer.org_id.is_(None)).count()   # platform workflow: platform customers
    assert n == pending and n > 0
    assert workflow_schedules(monday_1030_ist) == 0
    sunday = datetime(2026, 12, 13, 5, 0, tzinfo=timezone.utc)
    assert workflow_schedules(sunday) == 0   # Sunday is not ticked in the template


def test_delete_cancels_queued_calls_but_keeps_records():
    c = client()
    wf = make(c, "Temp", "kyc")
    cust = customer(c, "Arjun Mehta")
    cid = c.post("/api/calls", json={"customer_id": cust["id"], "flow": f"flow:{wf['id']}"}).json()["call_id"]
    talk(c, cid, "no")   # refused -> not completed -> callback queued
    r = c.delete(f"/api/workflows/{wf['id']}").json()
    assert r["callbacks_cancelled"] == 1
    assert c.get(f"/api/calls/{cid}").json()["workflow"]["name"] == "Temp"


# ------------------------------------------------------------------ form designer
def test_design_a_form_then_edit_it_as_a_new_version():
    c = client()
    body = {"code": "z", "title": "Address change", "fields": [
        {"label": "Full name", "section": "YOU"},
        {"label": "Gender", "options": [{"label": "Male"}, {"label": "Female"}, "Other"]},
        {"label": "New address", "help": {"en": "Write your new home address.", "kn": "ಹೊಸ ವಿಳಾಸ ಬರೆಯಿರಿ."}},
    ]}
    f = c.post("/api/forms", json=body).json()
    assert f["code"] == "Z" and [x["kind"] for x in f["fields"]] == ["full_name", "gender", "address"]
    assert f["fields"][1]["options"][2] == {"letter": "c", "label": "Other"} and f["fields"][2]["help"]["kn"]
    body["fields"].append({"label": "Signature"})
    g = c.put(f"/api/forms/{f['id']}", json=body).json()
    assert g["id"] != f["id"] and len(g["fields"]) == 4
    active = [x["id"] for x in c.get("/api/forms").json()]
    assert g["id"] in active and f["id"] not in active
    assert c.post("/api/forms", json={"title": "x", "fields": []}).status_code == 400
    assert c.post("/api/forms", json={"title": "x", "fields": [{"label": "a", "kind": "evil"}]}).status_code == 400


def test_designed_help_text_is_spoken_in_form_help():
    from server import form_agent
    form = {"id": "f1", "code": "Z", "title": "Address change", "fields": [
        {"n": 1, "label": "New address", "section": "", "kind": "address", "options": [],
         "help": {"en": "Write your new home address.", "hi": "अपना नया पता लिखिए।"}}]}
    state, _ = form_agent.start({"name": "", "language": "hi"}, "Astra Finance", [form])
    a = form_agent.FormCall(state, {"name": ""}, "Astra Finance", [form])
    assert "अपना नया पता लिखिए।" in a._describe(form["fields"][0])["text"]


def test_uploaded_pdf_pages_render_for_marking_boxes():
    c = client()
    up = c.post("/api/forms/upload", files={"file": ("a.pdf", (FIX / "Form_A_Account_Opening.pdf").read_bytes(), "application/pdf")}).json()
    info = c.get(f"/api/forms/{up['id']}").json()
    assert info["pages"] >= 1
    png = c.get(f"/api/forms/{up['id']}/page/1.png")
    assert png.status_code == 200 and png.content.startswith(b"\x89PNG")
    assert c.get(f"/api/forms/{up['id']}/page/99.png").status_code == 404
    fields = [{**x, "box": {"page": 1, "x": 10, "y": 20, "w": 30, "h": 4}} if x["n"] == 1 else x for x in info["fields"]]
    e = c.put(f"/api/forms/{up['id']}", json={"code": info["code"], "title": info["title"], "fields": fields}).json()
    assert e["fields"][0]["box"] == {"page": 1, "x": 10.0, "y": 20.0, "w": 30.0, "h": 4.0}
    assert c.get(f"/api/forms/{e['id']}/page/1.png").status_code == 200   # the new version keeps the PDF


# ------------------------------------------------------------------ dashboard and demo data
def test_dashboard_summary():
    c = client()
    d = c.get("/api/dashboard").json()
    for k in ("customers", "calls_today", "calls_7d", "pending_reviews", "per_day", "recent", "workflows", "customer_status"):
        assert k in d
    assert len(d["per_day"]) == 14


def test_sample_customers_only_in_demo_mode(monkeypatch):
    from server import db
    monkeypatch.setenv("DEMO_MODE", "false")
    assert db.demo_mode() is False
    monkeypatch.setenv("DEMO_MODE", "true")
    assert db.demo_mode() is True


# ------------------------------------------------------------------ sectors and cards
def test_every_sector_has_flows_and_preset_cards():
    used = {t["sector"] for t in workflows.TEMPLATES.values()}
    assert used <= set(workflows.SECTORS) and len(used) >= 7
    cards = workflows.preset_cards()
    assert {c["sector"] for c in cards} >= {"banking", "insurance", "microfinance", "healthcare", "education"}
    for c in cards:
        workflows.clean_card_block(c["block"])


def test_company_makes_its_own_cards_and_sector():
    c = client()
    r = c.post("/api/workflow-cards", json={"name": "Gold loan valuation", "sector": "Gold loans", "kind": "block",
                                            "block": {"type": "call.ask_yes_no", "config": {"text": {"en": "Is your gold still pledged with us?"}}}})
    assert r.status_code == 200, r.text
    card = r.json()
    lib = c.get("/api/workflows/blocks").json()
    assert lib["sectors"]["Gold loans"] == "Gold loans" and any(x["id"] == card["id"] for x in lib["cards"])
    assert c.post("/api/workflow-cards", json={"name": "x", "block": {"type": "trigger.manual"}}).status_code == 400
    assert c.post("/api/workflow-cards", json={"name": "x", "block": {"type": "call.say", "config": {"text": ""}}}).status_code == 400
    wf = make(c, "Base", "insurance_renewal")
    flow = c.post("/api/workflow-cards", json={"name": "Our renewal", "sector": "Gold loans", "kind": "flow",
                                               "workflow_id": wf["id"]}).json()
    copy_ = c.post("/api/workflows", json={"name": "From card", "template": f"card:{flow['id']}"}).json()
    assert copy_["graph"] == wf["graph"] and not copy_["problems"]
    assert c.delete(f"/api/workflow-cards/{card['id']}").json()["ok"]


# ------------------------------------------------------------------ security
def test_positions_must_be_numbers():
    g = copy.deepcopy(workflows.TEMPLATES["kyc"]["graph"])
    g["nodes"][0]["x"] = '0px;background:url(x)"><img src=x onerror=alert(1)>'
    assert "bad position" in workflows.validate(g)[0]


def test_inbound_caller_hears_no_record_details_before_verification():
    g = graph(("t", "trigger.inbound", {}), ("s", "call.say", {"text": "Hello {name}, answer {answer.x}"}),
              ("a", "call.confirm_field", {"field": "address"}), edges=[("t", "next", "s"), ("s", "next", "a")])
    cust = {"name": "Priya Nair", "language": "en", "address": "Flat 3B, Indiranagar", "date_of_birth": "1992-12-02",
            "pan_last4": "3047"}
    state, utt = workflows.start({"id": "w", "name": "In", "graph": g}, cust, "Astra Finance", inbound=True)
    assert "Priya" not in utt["en"] and "Indiranagar" not in utt["en"] and state["status"] == "Needs human"
    # after a passed date-of-birth check the details may be read out
    g2 = graph(("t", "trigger.inbound", {}), ("d", "call.verify_dob", {}), ("a", "call.confirm_field", {"field": "address"}),
               edges=[("t", "next", "d"), ("d", "match", "a")])
    state, utt = workflows.start({"id": "w", "name": "In", "graph": g2}, cust, "Astra Finance", inbound=True)
    state, utt, _ = workflows.handle(state, cust, "Astra Finance", "2 December 1992", 0.9)
    assert "Indiranagar" in utt["en"]


def test_malformed_drafts_are_never_stored():
    c = client()
    wf = make(c, "Draft2")
    bad = {"nodes": [{"id": "t", "type": "trigger.manual", "x": "1px\"><img>", "y": 0, "config": {}}], "edges": []}
    r = c.put(f"/api/workflows/{wf['id']}", json={"name": "Draft2", "graph": bad})
    assert r.status_code == 400 and "position" in r.json()["detail"]
    unfinished = {"nodes": [{"id": "t", "type": "trigger.manual", "x": 0, "y": 0, "config": {}}], "edges": []}
    assert c.put(f"/api/workflows/{wf['id']}", json={"name": "Draft2", "graph": unfinished}).status_code == 200


def test_templates_are_laid_out_readably():
    """Ready-made flows open tidy: no two blocks share a spot, at most four columns wide, all positions valid."""
    for key, t in workflows.TEMPLATES.items():
        g = t["graph"]
        spots = [(n["x"], n["y"]) for n in g["nodes"]]
        assert len(spots) == len(set(spots)), key
        assert max(x for x, _ in spots) <= 40 + 3 * workflows.COL_W, key
        assert workflows.structural_error(g) is None, key
        assert workflows.validate(g) == [], key
