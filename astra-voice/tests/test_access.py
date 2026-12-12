"""Sign in with Google / Microsoft / GitHub, invite links with roles, organisations with their own admins and
features, and the per-customer call language."""

import io
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from server import main, sso
from server.db import Invite, SessionLocal, StaffIdentity

H = {"X-Astra": "1"}
ADMIN_SECRET = "test-admin-password"   # set by conftest.py


def pw() -> str:
    return "Pw-" + secrets.token_urlsafe(12)   # generated, so no password-like literal sits in the repo


def fresh(name: str) -> str:
    return f"{name}{secrets.token_hex(3)}"


def login(user="admin", password=ADMIN_SECRET) -> TestClient:
    c = TestClient(main.app)
    c.__enter__()
    r = c.post("/api/auth/login", json={"username": user, "password": password})
    assert r.status_code == 200, r.text
    c.headers.update(H)
    return c


def admin() -> TestClient:
    return login()


def invite_and_join(by: TestClient, role: str, org_id: str | None = None) -> tuple[TestClient, str, str]:
    r = by.post("/api/invites", json={"role": role, "org_id": org_id, "note": "new teammate"})
    assert r.status_code == 200, r.text
    token = r.json()["path"].split("#", 1)[1]
    name, secret = fresh(role.replace("_", "")), pw()
    c = TestClient(main.app)
    c.__enter__()
    r = c.post("/api/invites/accept", json={"token": token, "username": name, "password": secret})
    assert r.status_code == 200, r.text
    c.headers.update(H)
    return c, name, secret


def new_org(features=None) -> str:
    body = {"name": fresh("Org ")} | ({"features": features} if features is not None else {})
    r = admin().post("/api/orgs", json=body)
    assert r.status_code == 200, r.text
    return r.json()["id"]


CSV = ("name,phone,language,date_of_birth,pan_last4,address\n"
       "Asha Patil,+91 9{n},auto,1990-01-02,1234,\"12 FC Road, Pune 411004\"\n")


def nine_digits() -> str:
    return str(secrets.randbelow(10 ** 9)).zfill(9)   # "+91 9" + these = a fresh 10-digit mobile number


def upload(c: TestClient, n: str) -> dict:
    r = c.post("/api/customers/upload", files={"file": ("c.csv", io.BytesIO(CSV.format(n=n).encode()), "text/csv")})
    assert r.status_code == 200 and r.json()["added"] == 1, r.text
    return next(x for x in c.get("/api/customers").json() if x["phone"].replace(" ", "").endswith(n))


# ------------------------------------------------------------------ per-customer language
def test_language_can_be_fixed_even_when_the_pin_code_says_otherwise():
    c = admin()
    cust = upload(c, nine_digits())
    assert cust["language"] == "auto"
    assert cust["auto_language"]["language"] == "mr" and "411004" in cust["auto_language"]["why"]
    r = c.patch(f"/api/customers/{cust['id']}", json={"language": "kannada"})
    assert r.status_code == 200 and r.json()["language"] == "kn"
    call = c.post("/api/calls", json={"customer_id": cust["id"]}).json()
    assert call["lang"] == "kn"                                    # the fixed language wins over the PIN code
    c.patch(f"/api/customers/{cust['id']}", json={"language": "auto"})
    assert c.post("/api/calls", json={"customer_id": cust["id"]}).json()["lang"] == "mr"
    assert c.patch(f"/api/customers/{cust['id']}", json={"language": "klingon"}).status_code == 400


def test_auditor_cannot_change_a_customer_language():
    aud, _, _ = invite_and_join(admin(), "auditor")
    cust = admin().get("/api/customers").json()[0]
    assert aud.patch(f"/api/customers/{cust['id']}", json={"language": "hi"}).status_code == 403


# ------------------------------------------------------------------ invites
def test_invite_fixes_the_role_and_works_once():
    a = admin()
    r = a.post("/api/invites", json={"role": "reviewer", "note": "Meera", "days": 3}).json()
    token = r["path"].split("#", 1)[1]
    assert r["state"] == "pending" and "#" in r["path"]           # token in the fragment, never sent to a server
    with TestClient(main.app) as anon:
        check = anon.post("/api/invites/check", json={"token": token}).json()
        assert check["role"] == "reviewer" and check["role_label"] == "Reviewer" and check["invited_by"] == "admin"
        name = fresh("meera")
        joined = anon.post("/api/invites/accept", json={"token": token, "username": name, "password": pw()})
        assert joined.status_code == 200 and joined.json()["role"] == "reviewer"
        me = anon.get("/api/auth/me").json()                       # signed in straight away
        assert me["username"] == name and "review" in me["permissions"] and "calls" not in me["permissions"]
        again = anon.post("/api/invites/accept", json={"token": token, "username": fresh("x"), "password": pw()})
        assert again.status_code == 410
    assert any(i["used_by"] == name and i["state"] == "used" for i in a.get("/api/invites").json())


def test_withdrawn_expired_and_made_up_invites_do_not_work():
    a = admin()
    r = a.post("/api/invites", json={"role": "agent"}).json()
    assert a.delete(f"/api/invites/{r['id']}").status_code == 200
    r2 = a.post("/api/invites", json={"role": "agent"}).json()
    with SessionLocal() as db:
        db.get(Invite, r2["id"]).expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    with TestClient(main.app) as anon:
        for path, code in ((r["path"], 410), (r2["path"], 410), ("/invite.html#not-a-real-token", 404)):
            t = path.split("#", 1)[1]
            assert anon.post("/api/invites/check", json={"token": t}).status_code == code
            assert anon.post("/api/invites/accept", json={"token": t, "username": fresh("z"), "password": pw()}).status_code == code


def test_invite_refuses_weak_password_without_using_up_the_link():
    r = admin().post("/api/invites", json={"role": "agent"}).json()
    token = r["path"].split("#", 1)[1]
    with TestClient(main.app) as anon:
        assert anon.post("/api/invites/accept", json={"token": token, "username": fresh("w"), "password": "short"}).status_code == 400
        assert anon.post("/api/invites/accept", json={"token": token, "username": "admin", "password": pw()}).status_code == 409
        assert anon.post("/api/invites/accept", json={"token": token, "username": fresh("w"), "password": pw()}).status_code == 200


def test_only_team_managers_can_invite():
    agent, _, _ = invite_and_join(admin(), "agent")
    assert agent.post("/api/invites", json={"role": "agent"}).status_code == 403
    assert agent.get("/api/users").status_code == 403


# ------------------------------------------------------------------ organisations
def test_org_admin_runs_only_their_own_organisation():
    a = admin()
    org = new_org()
    other = new_org()
    oa, oa_name, _ = invite_and_join(a, "org_admin", org)
    me = oa.get("/api/auth/me").json()
    assert me["org_id"] == org and me["role"] == "org_admin" and "team" in me["permissions"] and "orgs" not in me["permissions"]

    # customers: theirs only, both ways
    mine = upload(oa, nine_digits())
    assert [c["id"] for c in oa.get("/api/customers").json()] == [mine["id"]]
    platform_cust = a.get("/api/customers").json()[0]
    assert platform_cust["id"] != mine["id"]
    assert oa.get(f"/api/customers/{platform_cust['id']}").status_code == 404
    assert oa.post("/api/calls", json={"customer_id": platform_cust["id"]}).status_code == 404
    call = oa.post("/api/calls", json={"customer_id": mine["id"]}).json()
    assert a.get(f"/api/calls/{call['call_id']}").status_code == 200        # the platform admin sees everything
    other_admin, _, _ = invite_and_join(a, "org_admin", other)
    assert other_admin.get(f"/api/calls/{call['call_id']}").status_code == 404
    assert other_admin.get("/api/customers").json() == []
    assert other_admin.get("/api/dashboard").json()["customers"] == 0

    # workflows: made in the org, invisible to the other org
    wf = oa.post("/api/workflows", json={"name": "Org flow", "template": None}).json()
    assert wf["id"] in [w["id"] for w in oa.get("/api/workflows").json()]
    assert other_admin.get(f"/api/workflows/{wf['id']}").status_code == 404
    assert other_admin.post(f"/api/workflows/{wf['id']}/active", json={"active": True}).status_code == 404

    # team: invites only into their own organisation, never a platform admin
    assert oa.post("/api/invites", json={"role": "admin"}).status_code == 400
    assert oa.post("/api/invites", json={"role": "agent", "org_id": other}).status_code == 403
    agent, agent_name, _ = invite_and_join(oa, "agent")
    assert agent.get("/api/auth/me").json()["org_id"] == org
    assert {u["username"] for u in oa.get("/api/users").json()} == {oa_name, agent_name}
    platform_user = next(u for u in a.get("/api/users").json() if u["username"] == "admin")
    assert oa.patch(f"/api/users/{platform_user['id']}", json={"active": False}).status_code == 404
    assert oa.get("/api/orgs").status_code == 403
    assert oa.post("/api/forms", json={"title": "x", "fields": []}).status_code == 403   # paper forms: platform only


def test_features_switched_off_are_gone_for_the_whole_organisation():
    org = new_org(features=["customers", "calls"])
    oa, _, _ = invite_and_join(admin(), "org_admin", org)
    perms = oa.get("/api/auth/me").json()["permissions"]
    assert "customers" in perms and "calls" in perms and "team" in perms
    assert not {"workflows", "workflows_edit", "review", "metrics", "forms"} & set(perms)
    r = oa.get("/api/workflows")
    assert r.status_code == 403 and "switched off" in r.json()["detail"]
    assert oa.get("/api/reviews").status_code == 403 and oa.get("/api/metrics").status_code == 403
    admin().patch(f"/api/orgs/{org}", json={"features": ["customers", "calls", "workflows"]})
    assert oa.get("/api/workflows").status_code == 200                       # applies at once, no re-login
    assert admin().patch(f"/api/orgs/{org}", json={"features": ["teleport"]}).status_code == 400


def test_switching_an_organisation_off_signs_its_people_out():
    org = new_org()
    oa, name, secret = invite_and_join(admin(), "org_admin", org)
    admin().patch(f"/api/orgs/{org}", json={"active": False})
    assert oa.get("/api/customers").status_code == 401
    with TestClient(main.app) as c:
        assert c.post("/api/auth/login", json={"username": name, "password": secret}).status_code == 403
    admin().patch(f"/api/orgs/{org}", json={"active": True})
    assert login(name, secret).get("/api/customers").status_code == 200


def test_roles_need_the_right_kind_of_account():
    a = admin()
    org = new_org()
    assert a.post("/api/invites", json={"role": "org_admin"}).status_code == 400           # which organisation?
    assert a.post("/api/invites", json={"role": "admin", "org_id": org}).status_code == 400
    assert a.post("/api/orgs", json={"name": a.get("/api/orgs").json()["orgs"][0]["name"].upper()}).status_code == 409


# ------------------------------------------------------------------ sign in with Google / Microsoft / GitHub
@pytest.fixture
def google(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "cid.apps.example")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "x")
    who = {"subject": "g-" + secrets.token_hex(6), "email": "someone@example.com", "email_verified": True, "name": "S"}
    monkeypatch.setattr(sso, "finish", lambda pid, code, uri, verifier: dict(who))
    return who


def _go(c: TestClient, start_url: str, method="get"):
    """Follow our start step, pretend the provider sent the browser back, and return the callback's answer."""
    r = c.post(start_url) if method == "post" else c.get(start_url, follow_redirects=False)
    url = r.json()["url"] if method == "post" else r.headers["location"]
    q = parse_qs(urlparse(url).query)
    return c.get("/api/auth/sso/google/callback", params={"code": "abc", "state": q["state"][0]}, follow_redirects=False), q


def test_sign_in_options_are_off_until_configured(monkeypatch):
    for k in ("GOOGLE", "MICROSOFT", "GITHUB"):
        monkeypatch.delenv(f"{k}_CLIENT_ID", raising=False)
    with TestClient(main.app) as c:
        assert c.get("/api/config").json()["sso"] == []
        assert c.get("/api/auth/sso/google/start", follow_redirects=False).status_code == 404


def test_google_start_uses_state_and_pkce(google):
    with TestClient(main.app) as c:
        assert c.get("/api/config").json()["sso"] == [{"id": "google", "name": "Google"}]
        r = c.get("/api/auth/sso/google/start", follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"].startswith("https://accounts.google.com/")
        q = parse_qs(urlparse(r.headers["location"]).query)
        assert q["code_challenge_method"] == ["S256"] and q["state"] and q["redirect_uri"][0].endswith("/api/auth/sso/google/callback")
        assert "samesite=lax" in r.headers["set-cookie"].lower() and "httponly" in r.headers["set-cookie"].lower()


def test_connect_google_on_profile_then_sign_in_lands_on_admin_profile(google):
    a = admin()
    r, _ = _go(a, "/api/auth/sso/google/link", method="post")
    assert r.status_code == 303 and r.headers["location"] == "/admin.html?linked=google#profile"
    linked = a.get("/api/auth/identities").json()["linked"]
    assert [i["provider"] for i in linked] == ["google"]

    with TestClient(main.app) as c:
        r, _ = _go(c, "/api/auth/sso/google/start")
        assert r.status_code == 303 and r.headers["location"] == "/admin.html#profile"
        c.headers.update(H)
        assert c.get("/api/auth/me").json()["username"] == "admin"
        assert c.get("/api/users").status_code == 200

    a.delete(f"/api/auth/identities/{linked[0]['id']}")
    with TestClient(main.app) as c:
        r, _ = _go(c, "/api/auth/sso/google/start")
        assert r.headers["location"].startswith("/login.html?sso_error=")
        assert c.get("/api/auth/me").status_code == 401


def test_a_google_account_links_to_one_staff_login_only(google):
    a = admin()
    _go(a, "/api/auth/sso/google/link", method="post")
    agent, _, _ = invite_and_join(a, "agent")
    r, _ = _go(agent, "/api/auth/sso/google/link", method="post")
    assert "sso_error=" in r.headers["location"] and agent.get("/api/auth/identities").json()["linked"] == []
    with SessionLocal() as db:
        db.query(StaffIdentity).filter(StaffIdentity.subject == google["subject"]).delete()
        db.commit()


def test_callback_refuses_a_state_it_did_not_issue(google):
    with TestClient(main.app) as c:
        c.get("/api/auth/sso/google/start", follow_redirects=False)
        r = c.get("/api/auth/sso/google/callback", params={"code": "abc", "state": "forged"}, follow_redirects=False)
        assert r.headers["location"].startswith("/login.html?sso_error=")
        assert c.get("/api/auth/me").status_code == 401
    with TestClient(main.app) as c:                                     # no cookie at all: started elsewhere
        r = c.get("/api/auth/sso/google/callback", params={"code": "abc", "state": "x"}, follow_redirects=False)
        assert "sso_error=" in r.headers["location"]


def test_admin_email_signs_in_the_admin_only_when_verified(google, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "Owner@Example.com")
    google.update(email="owner@example.com", email_verified=False)
    with TestClient(main.app) as c:
        r, _ = _go(c, "/api/auth/sso/google/start")
        assert "sso_error=" in r.headers["location"]
    google.update(email_verified=True)
    with TestClient(main.app) as c:
        r, _ = _go(c, "/api/auth/sso/google/start")
        assert r.headers["location"] == "/admin.html#profile"
        c.headers.update(H)
        assert c.get("/api/auth/me").json()["username"] == "admin"
    with SessionLocal() as db:                                          # it was linked on the way
        assert db.query(StaffIdentity).filter(StaffIdentity.subject == google["subject"]).count() == 1


def test_deactivated_staff_cannot_sign_in_with_google(google):
    a = admin()
    agent, name, _ = invite_and_join(a, "agent")
    _go(agent, "/api/auth/sso/google/link", method="post")
    uid = next(u["id"] for u in a.get("/api/users").json() if u["username"] == name)
    a.patch(f"/api/users/{uid}", json={"active": False})
    with TestClient(main.app) as c:
        r, _ = _go(c, "/api/auth/sso/google/start")
        assert "sso_error=" in r.headers["location"] and c.get("/api/auth/me").status_code == 401


def test_agent_signing_in_goes_where_they_were_heading(google):
    agent, _, _ = invite_and_join(admin(), "agent")
    _go(agent, "/api/auth/sso/google/link", method="post")
    with TestClient(main.app) as c:
        r, _ = _go(c, "/api/auth/sso/google/start?next=/customers.html")
        assert r.headers["location"] == "/customers.html"
    with TestClient(main.app) as c:                                     # never off-site
        r, _ = _go(c, "/api/auth/sso/google/start?next=//evil.example")
        assert r.headers["location"] == "/"


def test_privacy_and_terms_pages_are_public():
    c = TestClient(main.app)
    for page in ("/privacy.html", "/terms.html"):
        r = c.get(page)
        assert r.status_code == 200 and "Astra Voice" in r.text
    assert "Limited Use" in c.get("/privacy.html").text   # Google's publishing review looks for this
    assert "/privacy.html" in c.get("/login.html").text


def test_docker_compose_passes_the_sign_in_settings():
    from pathlib import Path
    compose = (Path(__file__).resolve().parents[2] / "docker-compose.yml").read_text(encoding="utf-8")
    for key in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "MICROSOFT_CLIENT_ID", "MICROSOFT_CLIENT_SECRET",
                "MICROSOFT_TENANT", "GITHUB_CLIENT_ID", "GITHUB_CLIENT_SECRET", "ADMIN_EMAIL"):
        assert f"{key}: ${{{key}:-}}" in compose, key
