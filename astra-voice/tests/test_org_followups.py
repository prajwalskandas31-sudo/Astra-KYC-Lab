"""Follow-ups from the break-it pass on organisations: invites die with their sender's right to invite, phone
triggers run the caller's own organisation's workflow, and organisations never see the platform's anchor log."""

from server.db import Callback, SessionLocal
from tests.test_access import admin, invite_and_join, new_org, nine_digits, upload


def _invite(by, role="agent", org_id=None) -> str:
    r = by.post("/api/invites", json={"role": role, "org_id": org_id})
    assert r.status_code == 200, r.text
    return r.json()["path"].split("#", 1)[1]


def _check(token):
    from fastapi.testclient import TestClient
    from server import main
    return TestClient(main.app).post("/api/invites/check", headers={"X-Astra": "1"}, json={"token": token})


# ------------------------------------------------------------------ invites and their sender
def test_invites_from_a_deactivated_org_admin_stop_working():
    org = new_org()
    boss, name, _ = invite_and_join(admin(), "org_admin", org)
    token = _invite(boss, "agent", org)
    assert _check(token).status_code == 200
    a = admin()
    uid = next(u["id"] for u in a.get("/api/users").json() if u["username"] == name)
    assert a.patch(f"/api/users/{uid}", json={"active": False}).status_code == 200
    r = _check(token)
    assert r.status_code == 410 and "withdrawn" in r.json()["detail"]
    inv = next(i for i in a.get("/api/invites").json() if i["created_by"] == name)
    assert inv["state"] == "revoked"


def test_invites_stop_working_when_the_sender_is_demoted():
    org = new_org()
    boss, name, _ = invite_and_join(admin(), "org_admin", org)
    token = _invite(boss, "agent", org)
    a = admin()
    uid = next(u["id"] for u in a.get("/api/users").json() if u["username"] == name)
    assert a.patch(f"/api/users/{uid}", json={"role": "agent"}).status_code == 200
    assert _check(token).status_code == 410


def test_platform_admin_invites_keep_working():
    token = _invite(admin(), "reviewer")
    assert _check(token).status_code == 200


# ------------------------------------------------------------------ phone triggers per organisation
def _activate(c, template="rekyc") -> str:
    wf = c.post("/api/workflows", json={"name": "Org re-KYC", "template": template}).json()
    r = c.post(f"/api/workflows/{wf['id']}/active", json={"active": True})
    assert r.status_code == 200, r.text
    return wf["id"]


def test_missed_call_runs_the_callers_own_organisation_workflow():
    org = new_org()
    boss, _, _ = invite_and_join(admin(), "org_admin", org)
    n = nine_digits()
    cust = upload(boss, n)
    wf_id = _activate(boss)
    r = boss.post("/api/telephony/missed-call?key=hook-secret", data={"From": "+919" + n})
    assert r.status_code == 200
    with SessionLocal() as db:
        cb = db.query(Callback).filter(Callback.customer_id == cust["id"], Callback.source == "missed_call").one()
        assert cb.flow == f"flow:{wf_id}"


def test_no_organisation_workflow_when_its_workflows_feature_is_off():
    org = new_org(["customers", "calls", "review", "metrics"])
    boss, _, _ = invite_and_join(admin(), "org_admin", org)
    n = nine_digits()
    cust = upload(boss, n)
    boss.post("/api/telephony/missed-call?key=hook-secret", data={"From": "+919" + n})
    with SessionLocal() as db:
        cb = db.query(Callback).filter(Callback.customer_id == cust["id"], Callback.source == "missed_call").one()
        assert not cb.flow.startswith("flow:")   # plain KYC callback, no workflow


# ------------------------------------------------------------------ anchor log
def test_organisations_see_only_their_own_anchored_calls():
    org = new_org()
    boss, _, _ = invite_and_join(admin(), "org_admin", org)
    for path in ("/api/admin/anchors", "/api/metrics"):
        r = boss.get(path)
        assert r.status_code == 200, r.text
        a = r.json() if path.endswith("anchors") else r.json()["anchors"]
        assert a["entries"] == 0 and "path" not in a
    assert boss.get("/api/admin/anchors").json()["warnings"] == []
    assert "path" in admin().get("/api/admin/anchors").json()


def test_a_number_on_file_in_two_organisations_matches_nobody():
    victim, attacker = new_org(), new_org()
    v_boss, _, _ = invite_and_join(admin(), "org_admin", victim)
    a_boss, _, _ = invite_and_join(admin(), "org_admin", attacker)
    n = nine_digits()
    real = upload(v_boss, n)
    fake = upload(a_boss, n)   # the other organisation uploads the same phone number
    _activate(a_boss)
    a_boss.post("/api/telephony/missed-call?key=hook-secret", data={"From": "+919" + n})
    with SessionLocal() as db:
        assert db.query(Callback).filter(Callback.customer_id.in_([real["id"], fake["id"]])).count() == 0
