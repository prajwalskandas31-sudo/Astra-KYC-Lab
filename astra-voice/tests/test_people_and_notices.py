"""My profile (editable vs frozen), the editable page footer, notifications under the bell (send, preview data,
history, who sees what), the organisation chart with its edits, and the pages that hold them."""
from pathlib import Path

from tests.test_access import admin, fresh, invite_and_join, new_org

WEB = Path(__file__).resolve().parent.parent / "web"


# ------------------------------------------------------------------ my profile
def test_people_edit_their_own_details_but_not_the_access_they_were_given():
    org = new_org()
    agent, name, _ = invite_and_join(admin(), "agent", org)
    me = agent.get("/api/me/profile").json()
    assert me["username"] == name and me["role"] == "agent" and set(me["frozen"]) >= {"username", "role", "org"}
    assert agent.get("/api/auth/me").json()["tour_done"] is False           # new people get the guided tour

    r = agent.put("/api/me/profile", json={"full_name": "  Asha   Rao ", "phone": "+91 98450 00000", "title": "KYC lead",
                                           "email": "asha@example.in", "role": "admin", "username": "boss", "org_id": None})
    assert r.status_code == 200, r.text
    got = r.json()
    assert got["profile"] == {"full_name": "Asha Rao", "phone": "+91 98450 00000", "title": "KYC lead", "email": "asha@example.in"}
    assert got["username"] == name and got["role"] == "agent" and got["org"]        # the extra keys changed nothing
    assert agent.get("/api/auth/me").json()["full_name"] == "Asha Rao"
    assert any(u["full_name"] == "Asha Rao" for u in admin().get("/api/users").json())   # the Team list shows it
    home = (WEB / "js" / "home.js").read_text(encoding="utf-8")
    assert "me.full_name" in home                                    # the Dashboard greets people by their name

    assert agent.put("/api/me/profile", json={"phone": "call me"}).status_code == 400
    assert agent.put("/api/me/profile", json={"email": "not-an-email"}).status_code == 400
    assert agent.put("/api/me/profile", json={"full_name": "x" * 81}).status_code == 400

    ev = admin().get(f"/api/admin/events?user={name}&action=profile.&days=1").json()
    assert ev and ev[0]["changes"]["full_name"] == ["", "Asha Rao"]

    assert agent.post("/api/me/tour", json={"done": True}).json() == {"tour_done": True}
    assert agent.get("/api/auth/me").json()["tour_done"] is True


# ------------------------------------------------------------------ footer note
def test_only_the_platform_admin_edits_the_footer_note_and_everyone_sees_it():
    boss = admin()
    org_admin, _, _ = invite_and_join(boss, "org_admin", new_org())
    default = boss.get("/api/site/footer").json()["default"]
    assert org_admin.put("/api/site/footer", json={"text": "Hacked"}).status_code == 403
    r = boss.put("/api/site/footer", json={"text": "Astra Voice helps confirm KYC details by phone."})
    assert r.status_code == 200 and r.json()["updated_by"] == "admin"
    assert org_admin.get("/api/config").json()["footer_note"] == "Astra Voice helps confirm KYC details by phone."
    assert boss.put("/api/site/footer", json={"text": "x" * 601}).status_code == 422
    assert boss.put("/api/site/footer", json={"text": "   "}).json()["text"] == default     # empty = back to the default
    ev = boss.get("/api/admin/events?action=site.footer&days=1").json()
    assert ev and ev[0]["changes"]["footer"][1] == default


def test_the_header_shows_the_organisation_not_a_made_up_business_name():
    org = new_org()
    agent, _, _ = invite_and_join(admin(), "agent", org)
    cfg = agent.get("/api/config").json()
    assert cfg["org_name"] and cfg["header_name"] == cfg["org_name"]
    assert admin().get("/api/config").json()["header_name"] == "Astra Voice"
    for f in ("customers.js", "home.js", "common.js"):
        assert "Astra Finance" not in (WEB / "js" / f).read_text(encoding="utf-8")


# ------------------------------------------------------------------ notifications
def test_org_admins_send_notifications_to_their_own_people_only():
    boss = admin()
    org_a, org_b = new_org(), new_org()
    a_admin, a_name, _ = invite_and_join(boss, "org_admin", org_a)
    a_agent, _, _ = invite_and_join(boss, "agent", org_a)
    a_auditor, _, _ = invite_and_join(boss, "auditor", org_a)
    b_agent, _, _ = invite_and_join(boss, "agent", org_b)

    r = a_admin.post("/api/notifications", json={"title": "Calls pause at 4 pm", "body": "Network work.", "level": "warning",
                                                "link": "/queue.html", "roles": ["agent"], "org_id": org_b})
    assert r.status_code == 200, r.text
    n = r.json()
    assert n["org_id"] == org_a                                  # an org admin cannot aim at another organisation

    assert a_agent.get("/api/notifications").json()["unread"] == 1
    assert a_auditor.get("/api/notifications").json()["unread"] == 0     # not in the chosen roles
    assert b_agent.get("/api/notifications").json()["unread"] == 0       # another organisation
    assert a_agent.post("/api/notifications", json={"title": "Hi"}).status_code == 403   # agents cannot send

    assert a_agent.post("/api/notifications/read", json={"ids": [n["id"]]}).json()["marked"] == 1
    assert a_agent.get("/api/notifications").json()["unread"] == 0
    sent = a_admin.get("/api/notifications/sent").json()
    assert sent[0]["id"] == n["id"] and sent[0]["read_by"] == 1 and sent[0]["created_by"] == a_name
    assert all(s["org_id"] == org_a for s in sent)

    for bad in ({"title": "x", "level": "info"}, {"title": "Fine", "level": "loud"},
                {"title": "Fine", "link": "https://evil.example/"}, {"title": "Fine", "link": "//evil.example/x"},
                {"title": "Fine", "link": "/\\evil.example"}, {"title": "Fine", "roles": ["king"]}):
        assert a_admin.post("/api/notifications", json=bad).status_code in (400, 422), bad


def test_platform_admins_notify_everyone_or_one_organisation_and_see_the_whole_history():
    boss = admin()
    org = new_org()
    agent, _, _ = invite_and_join(boss, "agent", org)
    title = fresh("Maintenance tonight ")
    assert boss.post("/api/notifications", json={"title": title, "level": "urgent"}).status_code == 200
    items = agent.get("/api/notifications").json()["items"]
    assert any(i["title"] == title and i["level"] == "urgent" and i["read"] is False for i in items)
    one = fresh("Only you ")
    assert boss.post("/api/notifications", json={"title": one, "org_id": org}).status_code == 200
    assert any(i["title"] == one for i in agent.get("/api/notifications").json()["items"])
    assert {title, one} <= {s["title"] for s in boss.get("/api/notifications/sent").json()}
    assert agent.post("/api/notifications/read", json={"all": True}).status_code == 200
    assert agent.get("/api/notifications").json()["unread"] == 0


def test_a_decided_number_request_notifies_the_org_admins():
    boss = admin()
    org = new_org()
    oa, _, _ = invite_and_join(boss, "org_admin", org)
    r = oa.post("/api/org/number-requests", json={"kind": "local", "area": "Bengaluru", "note": "for KYC calls"})
    assert r.status_code == 200, r.text
    assert boss.post(f"/api/number-requests/{r.json()['requests'][0]['id']}/reject", json={"reason": "No numbers in that area yet"}).status_code == 200
    items = oa.get("/api/notifications").json()["items"]
    assert items[0]["kind"] == "auto" and "not approved" in items[0]["title"] and items[0]["link"] == "/org.html"


# ------------------------------------------------------------------ org chart
def test_the_org_chart_shows_who_is_where_and_admins_change_roles_move_and_remove_people():
    boss = admin()
    org_a, org_b = new_org(), new_org()
    oa, oa_name, _ = invite_and_join(boss, "org_admin", org_a)
    agent, agent_name, _ = invite_and_join(boss, "agent", org_a)

    chart = boss.get("/api/org-chart").json()
    assert chart["platform"] and chart["can_edit_orgs"]
    unit = next(o for o in chart["orgs"] if o["id"] == org_a)
    by_role = {r["role"]: [p["username"] for p in r["people"]] for r in unit["roles"]}
    assert oa_name in by_role["org_admin"] and agent_name in by_role["agent"]

    mine = oa.get("/api/org-chart").json()                      # an org admin sees only their organisation
    assert mine["platform"] is None and [o["id"] for o in mine["orgs"]] == [org_a] and not mine["can_edit_orgs"]
    agent_id = next(p["id"] for r in unit["roles"] for p in r["people"] if p["username"] == agent_name)

    assert oa.patch(f"/api/users/{agent_id}", json={"role": "reviewer"}).status_code == 200
    assert oa.patch(f"/api/users/{agent_id}", json={"org_id": org_b}).status_code == 403     # only platform admins move people
    r = boss.patch(f"/api/users/{agent_id}", json={"org_id": org_b})
    assert r.status_code == 200 and r.json()["org_id"] == org_b and r.json()["role"] == "reviewer"
    assert boss.patch(f"/api/users/{agent_id}", json={"org_id": "", "role": "org_admin"}).status_code == 400
    assert oa.delete(f"/api/users/{agent_id}").status_code == 404                           # no longer in their organisation
    assert boss.delete(f"/api/users/{agent_id}").status_code == 200
    assert agent.get("/api/auth/me").status_code == 401                                     # the account is gone
    assert boss.get(f"/api/admin/events?action=user.deleted&days=1").json()[0]["target"] == agent_name


def test_organisations_are_added_renamed_and_deleted_only_when_they_hold_no_customer_records():
    boss = admin()
    r = boss.post("/api/orgs", json={"name": fresh("Chart Org ")})
    org = r.json()["id"]
    oa, _, _ = invite_and_join(boss, "org_admin", org)
    assert boss.patch(f"/api/orgs/{org}", json={"name": fresh("Renamed ")}).status_code == 200
    assert oa.delete(f"/api/orgs/{org}").status_code == 403
    c = oa.post("/api/customers", json={"name": "Kept Record", "phone": "+91 98450 12345", "language": "en",
                                         "date_of_birth": "1990-01-01", "pan_last4": "1234", "address": "1 MG Road, Bengaluru 560001"})
    assert c.status_code == 200, c.text
    held = boss.delete(f"/api/orgs/{org}")
    assert held.status_code == 409 and "customer record" in held.json()["detail"]
    assert oa.delete(f"/api/customers/{c.json()['id']}").status_code == 200
    assert boss.delete(f"/api/orgs/{org}").status_code == 200
    assert oa.get("/api/auth/me").status_code == 401                 # its accounts went with it
    assert all(o["id"] != org for o in boss.get("/api/org-chart").json()["orgs"])


def test_you_cannot_delete_yourself():
    boss = admin()
    me = next(p for r in boss.get("/api/org-chart").json()["platform"]["roles"] for p in r["people"] if p["me"])
    assert boss.delete(f"/api/users/{me['id']}").status_code == 400


# ------------------------------------------------------------------ the pages
def test_the_new_pages_are_served_and_every_staff_page_gets_the_shared_shell():
    c = admin()
    for page in ("/notifications.html", "/orgchart.html"):
        r = c.get(page)
        assert r.status_code == 200 and 'src="/js/fx.js"' in r.text
    common = (WEB / "js" / "common.js").read_text(encoding="utf-8")
    for group in ('"Home"', '"Calling"', '"Build"', '"Insights"', '"Settings"'):
        assert group in common
    shell = (WEB / "js" / "shell.js").read_text(encoding="utf-8")
    assert all(k in shell for k in ("Skip tour", "Previous", "Next", "bellBtn", "How this works", "About Astra Voice"))


def test_a_moved_persons_history_stays_with_the_organisation_they_acted_for():
    boss = admin()
    org_a, org_b = new_org(), new_org()
    a_admin, _, _ = invite_and_join(boss, "org_admin", org_a)
    b_admin, _, _ = invite_and_join(boss, "org_admin", org_b)
    mover, mover_name, _ = invite_and_join(boss, "agent", org_a)
    assert mover.put("/api/me/profile", json={"title": "Done in A"}).status_code == 200
    mover_id = next(u["id"] for u in a_admin.get("/api/users").json() if u["username"] == mover_name)
    assert boss.patch(f"/api/users/{mover_id}", json={"org_id": org_b}).status_code == 200
    seen_by_b = b_admin.get(f"/api/admin/events?user={mover_name}&days=1").json()
    assert not any(e["action"] == "profile.edited" for e in seen_by_b)       # done while in A: B never sees it
    assert any(e["action"] == "profile.edited" for e in a_admin.get(f"/api/admin/events?user={mover_name}&days=1").json())


def test_a_removed_accounts_username_is_never_given_to_someone_else():
    boss = admin()
    org = new_org()
    _, name, _ = invite_and_join(boss, "agent", org)
    uid = next(u["id"] for u in boss.get("/api/users").json() if u["username"] == name)
    assert boss.delete(f"/api/users/{uid}").status_code == 200
    r = boss.post("/api/invites", json={"role": "agent", "org_id": org})
    token = r.json()["path"].split("#", 1)[1]
    from fastapi.testclient import TestClient
    from server import main
    from tests.test_access import H, pw
    c = TestClient(main.app)
    taken = c.post("/api/invites/accept", json={"token": token, "username": name.upper(), "password": pw()}, headers=H)
    assert taken.status_code == 409 and "removed account" in taken.json()["detail"]
