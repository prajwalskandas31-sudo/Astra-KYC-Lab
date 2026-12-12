"""Adding one customer by hand ("Add customer"): the same checks as a CSV row."""

from tests.test_api import client

GOOD = {"name": "Sunita Rao", "phone": "98765 43210", "language": "kn", "date_of_birth": "1990-04-15",
        "pan_last4": "1234", "address": "12 MG Road, Hubli 580020"}


def test_add_customer_then_listed_and_callable():
    c = client()
    r = c.post("/api/customers", json=GOOD)
    assert r.status_code == 200, r.text
    new = r.json()
    assert new["name"] == "Sunita Rao" and new["language"] == "kn" and new["warning"] is None
    assert any(x["id"] == new["id"] for x in c.get("/api/customers").json())
    call = c.post("/api/calls", json={"customer_id": new["id"], "flow": "kyc"})
    assert call.status_code == 200, call.text


def test_same_number_twice_is_refused():
    c = client()
    assert c.post("/api/customers", json={**GOOD, "phone": "93333 22222"}).status_code == 200
    r = c.post("/api/customers", json={**GOOD, "name": "Someone Else", "phone": "+91 9333322222"})
    assert r.status_code == 409 and "already on the list" in r.text


def test_bad_input_is_refused():
    c = client()
    for bad in ({"name": ""}, {"phone": "12345"}, {"date_of_birth": "2999-01-01"}, {"pan_last4": "12"},
                {"language": "klingon"}, {"address": ""}, {"name": "x" * 121}):
        r = c.post("/api/customers", json={**GOOD, "phone": "91234 56789", **bad})
        assert r.status_code == 400, (bad, r.text)


def test_aadhaar_in_address_is_masked_and_language_defaults_to_auto():
    c = client()
    body = {k: v for k, v in GOOD.items() if k != "language"}
    r = c.post("/api/customers", json={**body, "phone": "90000 11111", "address": "Aadhaar 2345 6789 0123, Pune 411001"})
    assert r.status_code == 200, r.text
    new = r.json()
    assert new["language"] == "auto" and new["warning"] and "2345 6789 0123" not in new["address"]


def test_agents_may_add_single_customers_but_auditors_may_not():
    c = client()
    c.post("/api/users", json={"username": "add.agent", "password": "a-long-password", "role": "agent"})
    c.post("/api/users", json={"username": "add.auditor", "password": "a-long-password", "role": "auditor"})
    agent = client("add.agent", "a-long-password")
    r = agent.post("/api/customers", json={**GOOD, "phone": "9811122233"})
    assert r.status_code == 200, r.text
    assert agent.post("/api/customers/upload", files={"file": ("c.csv", b"name\n", "text/csv")}).status_code == 403
    assert client("add.auditor", "a-long-password").post("/api/customers", json=GOOD).status_code == 403


# ---------------------------------------------------------------- editing
def _new(c, phone):
    r = c.post("/api/customers", json={**GOOD, "phone": phone})
    assert r.status_code == 200, r.text
    return r.json()


def test_edit_changes_only_what_was_sent():
    c = client()
    cust = _new(c, "94444 10001")
    r = c.patch(f"/api/customers/{cust['id']}", json={"name": "Sunita R. Rao", "address": "4 Park Street, Kolkata 700016"})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["name"] == "Sunita R. Rao" and "Kolkata" in out["address"]
    assert out["language"] == "kn" and out["pan_last4"] == "1234" and out["date_of_birth"] == "1990-04-15"
    r = c.patch(f"/api/customers/{cust['id']}", json={"phone": "94444 10002", "pan_last4": "9876", "language": "hi"})
    out = r.json()
    assert r.status_code == 200 and out["pan_last4"] == "9876" and out["language"] == "hi" and out["phone"].endswith("10002")


def test_edit_refuses_bad_values_and_someone_elses_number():
    c = client()
    a, b = _new(c, "94444 20001"), _new(c, "94444 20002")
    assert c.patch(f"/api/customers/{a['id']}", json={"phone": "94444 20002"}).status_code == 409
    assert c.patch(f"/api/customers/{a['id']}", json={"phone": "94444 20001"}).status_code == 200   # own number is fine
    for bad in ({"name": ""}, {"pan_last4": "1"}, {"date_of_birth": "31-02-1990"}, {"phone": "555"}, {}):
        assert c.patch(f"/api/customers/{a['id']}", json=bad).status_code == 400, bad
    assert c.get(f"/api/customers/{b['id']}").json()["name"] == "Sunita Rao"


def test_edit_masks_aadhaar_and_needs_upload_permission():
    c = client()
    cust = _new(c, "94444 30001")
    r = c.patch(f"/api/customers/{cust['id']}", json={"address": "Aadhaar 2345 6789 0123, Pune 411001"})
    assert r.status_code == 200 and r.json()["warning"] and "2345 6789 0123" not in r.json()["address"]
    c.post("/api/users", json={"username": "edit.agent", "password": "a-long-password", "role": "agent"})
    agent = client("edit.agent", "a-long-password")
    assert agent.patch(f"/api/customers/{cust['id']}", json={"name": "Hacker"}).status_code == 403
