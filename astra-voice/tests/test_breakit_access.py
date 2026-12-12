"""Trying to break organisations, invites and sign-in: every way one organisation might reach another's data,
climb to a bigger role, reuse an invite, or slip through the Google / Microsoft / GitHub callback."""

import io
import secrets
import threading
from urllib.parse import parse_qs, quote, urlparse

import pytest
from fastapi.testclient import TestClient

from server import main, sso
from server.db import Callback, Customer, SessionLocal, StaffEvent, User

H = {"X-Astra": "1"}


def pw() -> str:
    return "Pw-" + secrets.token_urlsafe(12)


def fresh(name: str) -> str:
    return f"{name}{secrets.token_hex(3)}"


def login(user="admin", password="test-admin-password") -> TestClient:
    c = TestClient(main.app)
    c.__enter__()
    assert c.post("/api/auth/login", json={"username": user, "password": password}).status_code == 200
    c.headers.update(H)
    return c


def token_of(invite: dict) -> str:
    return invite["path"].split("#", 1)[1]


def join(by: TestClient, role: str, org_id=None) -> tuple[TestClient, str]:
    r = by.post("/api/invites", json={"role": role, "org_id": org_id})
    assert r.status_code == 200, r.text
    name = fresh(role.replace("_", ""))
    c = TestClient(main.app)
    c.__enter__()
    assert c.post("/api/invites/accept", json={"token": token_of(r.json()), "username": name, "password": pw()}).status_code == 200
    c.headers.update(H)
    return c, name


def org(features=None) -> str:
    body = {"name": fresh("Org ")} | ({"features": features} if features is not None else {})
    return login().post("/api/orgs", json=body).json()["id"]


def phone() -> str:
    return "+91 9" + str(secrets.randbelow(10 ** 9)).zfill(9)


def upload(c: TestClient, *phones: str) -> list[dict]:
    rows = "".join(f'P{i},{p},auto,1990-01-02,1234,"1 Main Road, Hubli 580020"\n' for i, p in enumerate(phones))
    r = c.post("/api/customers/upload", files={"file": ("c.csv", io.BytesIO(
        ("name,phone,language,date_of_birth,pan_last4,address\n" + rows).encode()), "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(scope="module")
def two_orgs(leave_no_trace):
    """Org A with a customer, a call, a workflow and a card; org B's admin is the attacker."""
    a_id, b_id = org(), org()
    a, a_name = join(login(), "org_admin", a_id)
    b, b_name = join(login(), "org_admin", b_id)
    upload(a, phone())
    cust = a.get("/api/customers").json()[0]
    call = a.post("/api/calls", json={"customer_id": cust["id"]}).json()
    wf = a.post("/api/workflows", json={"name": "A flow", "template": "kyc"}).json()
    card = a.post("/api/workflow-cards", json={"name": "A card", "kind": "flow", "workflow_id": wf["id"]}).json()
    inv = a.post("/api/invites", json={"role": "agent"}).json()
    agent_id = next(u["id"] for u in a.get("/api/users").json() if u["role"] == "org_admin")
    with SessionLocal() as db:
        cb = Callback(customer_id=cust["id"], source="staff", due_at=main.datetime.now(main.timezone.utc))
        db.add(cb)
        db.commit()
        cb_id = cb.id
    return {"a": a, "b": b, "a_name": a_name, "b_name": b_name, "a_id": a_id, "b_id": b_id, "cust": cust,
            "call": call["call_id"], "wf": wf["id"], "card": card["id"], "invite": inv["id"], "a_user": agent_id, "cb": cb_id}


# ------------------------------------------------------------------ one organisation reaching another's data
def test_every_door_into_another_organisation_is_shut(two_orgs):
    t, b = two_orgs, two_orgs["b"]
    cid, call, wf = t["cust"]["id"], t["call"], t["wf"]
    attempts = [
        ("get", f"/api/customers/{cid}", None),
        ("patch", f"/api/customers/{cid}", {"language": "hi"}),
        ("delete", f"/api/customers/{cid}", None),
        ("post", "/api/calls", {"customer_id": cid}),
        ("get", f"/api/calls/{call}", None),
        ("get", f"/api/calls/{call}/download", None),
        ("get", f"/api/calls/{call}/sms", None),
        ("post", f"/api/calls/{call}/turn", {"text": "yes"}),
        ("post", f"/api/calls/{call}/hangup", None),
        ("post", f"/api/calls/{call}/corrections/0", {"decision": "approve"}),
        ("post", f"/api/calls/{call}/flags/ack", None),
        ("get", f"/api/workflows/{wf}", None),
        ("put", f"/api/workflows/{wf}", {"name": "pwned"}),
        ("post", f"/api/workflows/{wf}/active", {"active": True}),
        ("delete", f"/api/workflows/{wf}", None),
        ("delete", f"/api/workflow-cards/{t['card']}", None),
        ("post", f"/api/callbacks/{t['cb']}/cancel", None),
        ("delete", f"/api/invites/{t['invite']}", None),
        ("patch", f"/api/users/{t['a_user']}", {"active": False}),
    ]
    for method, path, body in attempts:
        r = getattr(b, method)(path, **({"json": body} if body is not None else {}))
        assert r.status_code == 404, (method, path, r.status_code, r.text)
    # using A's card or A's workflow as a starting point
    assert b.post("/api/workflows", json={"name": "x", "template": f"card:{t['card']}"}).status_code == 400
    assert b.post("/api/workflow-cards", json={"name": "x", "kind": "flow", "workflow_id": wf}).status_code == 404
    assert b.post("/api/calls", json={"customer_id": cid, "flow": f"flow:{wf}"}).status_code == 404
    # and nothing of A shows up in B's lists
    for path in ("/api/customers", "/api/workflows", "/api/callbacks", "/api/reviews"):
        assert b.get(path).json() == [], path
    assert t["card"] not in [c["id"] for c in b.get("/api/workflows/blocks").json()["cards"]]
    assert all(i["id"] != t["invite"] for i in b.get("/api/invites").json())
    d = b.get("/api/dashboard").json()
    assert d["customers"] == 0 and d["recent"] == [] and d["workflows"]["total"] == 0
    # A's things still exist and work for A
    assert t["a"].get(f"/api/customers/{cid}").status_code == 200
    assert t["a"].get(f"/api/workflows/{wf}").json()["name"] == "A flow"


def test_activity_log_shows_only_the_organisations_own_people(two_orgs):
    b_events = two_orgs["b"].get("/api/admin/events").json()
    assert b_events and {e["user"] for e in b_events} == {two_orgs["b_name"]}
    all_users = {e["user"] for e in login().get("/api/admin/events").json()}
    assert two_orgs["a_name"] in all_users                       # the platform admin sees everyone


@pytest.mark.parametrize("name", ["system", "SYSTEM", "Workflow", "unknown", "telephony"])
def test_server_actor_names_cannot_be_taken(name):
    """An account named 'system' would be shown every system event, across organisations."""
    oa, _ = join(login(), "org_admin", org())
    r = oa.post("/api/invites", json={"role": "agent"}).json()
    with TestClient(main.app) as c:
        got = c.post("/api/invites/accept", json={"token": token_of(r), "username": name, "password": pw()})
        assert got.status_code == 400 and "reserved" in got.json()["detail"]
    assert login().post("/api/users", json={"username": name, "password": pw(), "role": "agent"}).status_code == 400


def test_same_phone_number_in_two_organisations_does_not_leak_either(two_orgs):
    """B uploading a number A already has must just work: 'already on the list' would tell B that A has that customer."""
    with SessionLocal() as db:
        a_phone = db.get(Customer, two_orgs["cust"]["id"]).phone
    r = upload(two_orgs["b"], a_phone)
    assert r["added"] == 1 and not r["errors"]
    again = upload(two_orgs["b"], a_phone)                        # but still no duplicates inside one organisation
    assert again["added"] == 0 and "already on the list" in again["errors"][0]


# ------------------------------------------------------------------ climbing to a bigger role
def test_an_organisation_admin_cannot_climb_or_reach_out(two_orgs):
    a, b_id = two_orgs["a"], two_orgs["b_id"]
    agent, agent_name = join(a, "agent")
    agent_id = next(u["id"] for u in a.get("/api/users").json() if u["username"] == agent_name)
    me_id = next(u["id"] for u in a.get("/api/users").json() if u["username"] == two_orgs["a_name"])
    assert a.patch(f"/api/users/{agent_id}", json={"role": "admin"}).status_code == 400
    assert a.patch(f"/api/users/{me_id}", json={"role": "admin"}).status_code == 400
    assert a.patch(f"/api/users/{me_id}", json={"active": False}).status_code == 400
    assert a.post("/api/users", json={"username": fresh("u"), "password": pw(), "role": "admin"}).status_code == 400
    assert a.post("/api/users", json={"username": fresh("u"), "password": pw(), "role": "agent", "org_id": b_id}).status_code == 403
    assert a.post("/api/invites", json={"role": "agent", "org_id": b_id}).status_code == 403
    for path in ("/api/orgs", f"/api/orgs/{two_orgs['a_id']}"):
        assert (a.get(path) if path == "/api/orgs" else a.patch(path, json={"features": list(main.security.FEATURES)})).status_code == 403
    assert a.post("/api/admin/retention/run").status_code == 403
    assert a.post("/api/demo/reset").status_code == 403
    # an agent in the organisation cannot manage the team at all
    assert agent.get("/api/users").status_code == 403 and agent.post("/api/invites", json={"role": "agent"}).status_code == 403
    assert agent.post("/api/workflows", json={"name": "x"}).status_code == 403
    # promoting inside the organisation is fine
    assert a.patch(f"/api/users/{agent_id}", json={"role": "org_admin"}).status_code == 200


def test_a_switched_off_feature_cannot_be_reached_by_any_path():
    o = org(features=["calls"])                                    # no customers, workflows, review, metrics, forms
    oa, _ = join(login(), "org_admin", o)
    blocked = [("get", "/api/customers"), ("get", "/api/workflows"), ("get", "/api/workflows/blocks"),
               ("get", "/api/reviews"), ("get", "/api/metrics"), ("get", "/api/forms"), ("get", "/api/callbacks"),
               ("post", "/api/workflow-cards"), ("post", "/api/workflows")]
    for method, path in blocked:
        r = getattr(oa, method)(path, **({"json": {"name": "x"}} if method == "post" else {}))
        assert r.status_code == 403 and "switched off" in r.json()["detail"], (path, r.text)
    r = oa.post("/api/customers/upload", files={"file": ("c.csv", io.BytesIO(b"name\n"), "text/csv")})
    assert r.status_code == 403
    assert oa.get("/api/users").status_code == 200                 # running the team is never switched off


def test_switched_off_organisation_cannot_get_back_in_any_way():
    o = org()
    oa, _ = join(login(), "org_admin", o)
    inv = oa.post("/api/invites", json={"role": "agent"}).json()
    login().patch(f"/api/orgs/{o}", json={"active": False})
    assert oa.get("/api/auth/me").status_code == 401
    with TestClient(main.app) as c:
        assert c.post("/api/invites/check", json={"token": token_of(inv)}).status_code == 410
        assert c.post("/api/invites/accept", json={"token": token_of(inv), "username": fresh("z"), "password": pw()}).status_code == 410
    assert login().post("/api/invites", json={"role": "agent", "org_id": o}).status_code == 200   # the platform can still prepare


# ------------------------------------------------------------------ invites
def test_one_invite_used_by_many_at_once_lets_in_exactly_one():
    inv = login().post("/api/invites", json={"role": "agent"}).json()
    results = []

    def go():
        with TestClient(main.app) as c:
            results.append(c.post("/api/invites/accept", json={"token": token_of(inv), "username": fresh("race"), "password": pw()}).status_code)

    threads = [threading.Thread(target=go) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert results.count(200) == 1, results
    with SessionLocal() as db:
        assert db.query(User).filter(User.username.like("race%")).count() == 1


def test_invite_tokens_resist_guessing_and_junk():
    with TestClient(main.app) as c:
        for junk in ("", " ", "a" * 199, "' OR 1=1 --", "../../etc/passwd", "%00"):
            assert c.post("/api/invites/check", json={"token": junk}).status_code == 404, junk
        assert c.post("/api/invites/check", json={"token": "a" * 5000}).status_code == 422
        inv = login().post("/api/invites", json={"role": "agent"}).json()
        t = token_of(inv)
        assert c.post("/api/invites/check", json={"token": t[:-1]}).status_code == 404     # one character off
        assert c.post("/api/invites/check", json={"token": t.upper()}).status_code == 404
    with SessionLocal() as db:                                     # only a keyed hash is stored, never the token
        from server.db import Invite
        stored = db.get(Invite, inv["id"]).token_hash
        assert t not in stored and len(stored) == 64


@pytest.mark.parametrize("days", [0, 31, -1, 10 ** 6])
def test_invite_lifetime_is_bounded(days):
    assert login().post("/api/invites", json={"role": "agent", "days": days}).status_code == 422


def test_invite_role_cannot_be_changed_on_the_way_in():
    inv = login().post("/api/invites", json={"role": "auditor"}).json()
    with TestClient(main.app) as c:
        r = c.post("/api/invites/accept", json={"token": token_of(inv), "username": fresh("aud"), "password": pw(),
                                                "role": "admin", "org_id": None})
        assert r.status_code == 200 and r.json()["role"] == "auditor"
        c.headers.update(H)
        assert c.get("/api/users").status_code == 403


# ------------------------------------------------------------------ automatic workflows stay inside their organisation
def test_csv_upload_trigger_runs_only_the_uploaders_workflow(two_orgs):
    platform = login()
    wf = platform.post("/api/workflows", json={"name": "Platform intake", "template": "kyc"}).json()
    try:
        assert platform.post(f"/api/workflows/{wf['id']}/active", json={"active": True}).status_code == 200
        r = upload(two_orgs["b"], phone())                         # B's upload must not start the platform's flow
        assert r["queued"] == 0 and r["workflow"] is None
        # and an org can switch on its own intake flow without clashing with the platform's
        own = two_orgs["b"].post("/api/workflows", json={"name": "B intake", "template": "kyc"}).json()
        assert two_orgs["b"].post(f"/api/workflows/{own['id']}/active", json={"active": True}).status_code == 200
        r = upload(two_orgs["b"], phone())
        assert r["queued"] == 1 and r["workflow"] == "B intake"
        two_orgs["b"].post(f"/api/workflows/{own['id']}/active", json={"active": False})
    finally:
        platform.post(f"/api/workflows/{wf['id']}/active", json={"active": False})


def test_daily_schedule_calls_only_its_own_organisations_customers(two_orgs):
    a = two_orgs["a"]
    wf = a.post("/api/workflows", json={"name": "A daily", "template": "emi"}).json()
    graph = wf["graph"]
    for n in graph["nodes"]:
        if n["type"] == "trigger.schedule":
            n["config"] = {"time": "00:00", "days": list(main.workflows.DAYS), "status": "Pending"}
    assert a.put(f"/api/workflows/{wf['id']}", json={"name": "A daily", "graph": graph}).status_code == 200
    try:
        assert a.post(f"/api/workflows/{wf['id']}/active", json={"active": True}).status_code == 200
        main.workflow_schedules()
        with SessionLocal() as db:
            queued = db.query(Callback).filter(Callback.flow == f"flow:{wf['id']}").all()
            assert queued and {cb.customer.org_id for cb in queued} == {two_orgs["a_id"]}
    finally:
        a.post(f"/api/workflows/{wf['id']}/active", json={"active": False})


# ------------------------------------------------------------------ sign-in callback tampering
@pytest.fixture
def providers(monkeypatch):
    for p in ("GOOGLE", "GITHUB"):
        monkeypatch.setenv(f"{p}_CLIENT_ID", "cid")
        monkeypatch.setenv(f"{p}_CLIENT_SECRET", "x")
    who = {"subject": "s-" + secrets.token_hex(6), "email": "", "email_verified": False, "name": ""}
    monkeypatch.setattr(sso, "finish", lambda *a: dict(who))
    return who


def _state(c: TestClient, url: str, method="get"):
    r = c.post(url) if method == "post" else c.get(url, follow_redirects=False)
    return parse_qs(urlparse(r.json()["url"] if method == "post" else r.headers["location"]).query)["state"][0]


def test_state_from_one_provider_does_not_open_another(providers):
    with TestClient(main.app) as c:
        state = _state(c, "/api/auth/sso/google/start")
        r = c.get("/api/auth/sso/github/callback", params={"code": "x", "state": state}, follow_redirects=False)
        assert "sso_error=" in r.headers["location"] and c.get("/api/auth/me").status_code == 401


def test_a_tampered_state_cookie_is_refused(providers):
    with TestClient(main.app) as c:
        state = _state(c, "/api/auth/sso/google/start")
        raw, sig = c.cookies.get("astra_sso").strip('"').rsplit(".", 1)
        forged = sso.pack_state({"p": "google", "s": state, "v": "x", "m": "link", "u": "anyone", "sv": 1})
        c.cookies.set("astra_sso", raw + "." + sig[::-1], path="/api/auth/sso")
        r = c.get("/api/auth/sso/google/callback", params={"code": "x", "state": state}, follow_redirects=False)
        assert "sso_error=" in r.headers["location"]
        assert forged.rsplit(".", 1)[1] != sig                     # a state can't be signed without the server key


def test_linking_dies_if_the_password_changed_meanwhile(providers):
    """Someone who started 'Connect Google' with a stolen session must not finish it after the owner reset things."""
    a = login()
    agent, name = join(a, "agent")
    state = _state(agent, "/api/auth/sso/google/link", method="post")
    uid = next(u["id"] for u in a.get("/api/users").json() if u["username"] == name)
    a.patch(f"/api/users/{uid}", json={"password": pw()})        # bumps session_version
    r = agent.get("/api/auth/sso/google/callback", params={"code": "x", "state": state}, follow_redirects=False)
    assert "sso_error=" in r.headers["location"]
    with SessionLocal() as db:
        from server.db import StaffIdentity
        assert db.query(StaffIdentity).filter(StaffIdentity.subject == providers["subject"]).count() == 0


def test_link_needs_a_signed_in_session_and_the_csrf_header(providers):
    with TestClient(main.app) as c:
        assert c.post("/api/auth/sso/google/link").status_code == 401
    a = login()
    a.headers.pop("X-Astra")
    assert a.post("/api/auth/sso/google/link").status_code == 403


@pytest.mark.parametrize("nxt", ["//evil.example", "/\\evil.example", "https://evil.example", "javascript:alert(1)", "/ok\r\nSet-Cookie: x=1"])
def test_next_after_sign_in_never_leaves_the_site(providers, nxt):
    a = login()
    agent, _ = join(a, "agent")
    agent.get("/api/auth/sso/google/callback", params={"code": "x", "state": _state(agent, "/api/auth/sso/google/link", method="post")},
              follow_redirects=False)
    with TestClient(main.app) as c:
        state = _state(c, f"/api/auth/sso/google/start?next={quote(nxt, safe='')}")
        r = c.get("/api/auth/sso/google/callback", params={"code": "x", "state": state}, follow_redirects=False)
        assert r.headers["location"] == "/", r.headers["location"]
    with SessionLocal() as db:
        from server.db import StaffIdentity
        db.query(StaffIdentity).filter(StaffIdentity.subject == providers["subject"]).delete()
        db.commit()


def test_unknown_provider_and_cancelled_sign_in(providers):
    with TestClient(main.app) as c:
        assert c.get("/api/auth/sso/myspace/start", follow_redirects=False).status_code == 404
        state = _state(c, "/api/auth/sso/google/start")
        r = c.get("/api/auth/sso/google/callback", params={"error": "access_denied", "state": state}, follow_redirects=False)
        assert "cancelled" in r.headers["location"]


def test_provider_errors_do_not_leak_into_the_page(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "cid")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "x")

    class Boom:
        status_code = 400
        def json(self):
            return {"error": "invalid_grant", "error_description": "secret-ish provider detail"}

    monkeypatch.setattr(main.sso.httpx.Client, "post", lambda self, *a, **k: Boom())
    with TestClient(main.app) as c:
        state = _state(c, "/api/auth/sso/google/start")
        r = c.get("/api/auth/sso/google/callback", params={"code": "x", "state": state}, follow_redirects=False)
        loc = r.headers["location"]
        assert "sso_error=" in loc and "secret-ish" not in loc and "invalid_grant" not in loc


# ------------------------------------------------------------------ customer language
def test_language_override_edge_cases():
    a = login()
    cust = a.get("/api/customers").json()[0]
    for value, want in (("AUTO", "auto"), (" Kannada ", "kn"), ("odia", "or"), ("location", "auto")):
        assert a.patch(f"/api/customers/{cust['id']}", json={"language": value}).json()["language"] == want
    for bad in ("", "xx", "<script>", "a" * 500):
        assert a.patch(f"/api/customers/{cust['id']}", json={"language": bad}).status_code == 400
    assert a.patch("/api/customers/guest", json={"language": "hi"}).status_code == 404
    assert a.patch(f"/api/customers/{cust['id']}", json={"language": "hi"}, headers={"X-Astra": ""}).status_code == 403
    a.patch(f"/api/customers/{cust['id']}", json={"language": "kn"})
