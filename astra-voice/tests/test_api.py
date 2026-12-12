from fastapi.testclient import TestClient

from server.main import app

H = {"X-Astra": "1"}


def client(user="admin", password="test-admin-password"):
    c = TestClient(app)
    c.__enter__()
    r = c.post("/api/auth/login", json={"username": user, "password": password})
    assert r.status_code == 200, r.text
    c.headers.update(H)
    return c


def sms_code(c, cid):
    msgs = c.get(f"/api/calls/{cid}/sms").json()
    assert msgs, "demo SMS outbox is empty"
    return msgs[-1]["body"][:4]


def test_ui_and_config_without_keys():
    with TestClient(app) as c:
        assert "Astra Voice" in c.get("/").text
        assert set(c.get("/api/config").json()) == {"business_name", "demo_mode", "demo_login", "sso"}   # public: login page only
        c.post("/api/auth/login", json={"username": "admin", "password": "test-admin-password"})
        cfg = c.get("/api/config").json()
        assert cfg["provider"]["active"] == "demo" and cfg["provider"]["warnings"]
        assert {l["code"] for l in cfg["languages"]} == {"en", "hi", "kn", "ta", "te", "mr", "bn", "gu", "ml", "pa", "or"}
        c.post("/api/auth/logout", headers={"X-Astra": "1"})
        assert c.get("/api/customers").status_code == 401   # staff login required
        assert c.post("/api/tts", json={"text": "hi", "lang": "en", "call_id": "x"}).status_code == 401


def test_full_call_with_helper_and_sms_code():
    c = client()
    cust = next(x for x in c.get("/api/customers").json() if x["name"] == "Ramesh Kumar")
    r = c.post("/api/calls", json={"customer_id": cust["id"]}).json()
    cid = r["call_id"]
    assert r["lang"] == "kn" and "grievance" in r["say"]["en"] and "stop" in r["say"]["en"]
    for text in ["ಹೌದು", "ಹೌದು, ನನ್ನ ಮಗ", "12 ಜೂನ್ 1978"]:
        r = c.post(f"/api/calls/{cid}/turn", json={"text": text, "confidence": 0.9}).json()
    assert r["step"] == "otp"
    code = sms_code(c, cid)
    for text in [" ".join(code), "ಹೌದು", "ಇಲ್ಲ, 21 MG Road, Hubli", "ಹೌದು"]:
        r = c.post(f"/api/calls/{cid}/turn", json={"text": text, "confidence": 0.9}).json()
    assert r["ended"] and r["status"] == "Completed", r

    rec = c.get(f"/api/calls/{cid}").json()
    assert rec["consent"]["given"] and rec["assisted"]["helper"] == "ಮಗ"
    assert rec["verification"]["sms_code"] == "matched" and "SMS code" in rec["verification"]["result"]
    assert rec["fields"]["address"]["corrected_to"] == "21 MG Road, Hubli"
    assert rec["audit"]["integrity"] == "intact and anchored"
    assert not any(code in t["text"] for t in rec["transcript"] if t["speaker"] == "customer")  # code never stored
    assert c.get(f"/api/calls/{cid}/download?format=txt").status_code == 200
    assert c.post(f"/api/calls/{cid}/turn", json={"text": "yes"}).status_code == 409

    q = c.get("/api/reviews").json()
    assert any(x["kind"] == "correction" and x["call_id"] == cid for x in q)
    assert any(x["kind"] == "flag" and x["call_id"] == cid for x in q)   # assisted call flagged
    m = c.get("/api/metrics").json()
    assert m["finished_calls"] >= 1 and m["anchors"]["valid"]


def test_wrong_sms_code_twice_needs_human():
    c = client()
    cust = next(x for x in c.get("/api/customers").json() if x["language"] == "en")
    y, mo, d = cust["date_of_birth"].split("-")
    cid = c.post("/api/calls", json={"customer_id": cust["id"]}).json()["call_id"]
    for t in ["yes", "no", f"{int(d)} {mo} {y}"]:
        c.post(f"/api/calls/{cid}/turn", json={"text": t})
    real = sms_code(c, cid)
    wrong = f"{(int(real) + 1) % 10000:04d}"
    c.post(f"/api/calls/{cid}/turn", json={"text": wrong})
    r = c.post(f"/api/calls/{cid}/turn", json={"text": wrong}).json()
    assert r["ended"] and r["status"] == "Needs human"


def test_hangup_schedules_callback_and_csv_upload():
    c = client()
    cust = c.get("/api/customers").json()[0]
    cid = c.post("/api/calls", json={"customer_id": cust["id"]}).json()["call_id"]
    assert c.post(f"/api/calls/{cid}/hangup").json()["status"] == "No answer"
    assert any(cb["customer_id"] == cust["id"] and cb["status"] == "scheduled" for cb in c.get("/api/callbacks").json())

    csv = "name,phone,language,date_of_birth,pan_last4,address\nTest User,+91 70000 10001,Tamil,12/06/1978,4821,Hubli\nBad,,xx,,,\n"
    r = c.post("/api/customers/upload", files={"file": ("c.csv", csv, "text/csv")}).json()
    assert r["added"] == 1 and len(r["errors"]) == 1
    bad = "name,phone,language,date_of_birth,pan_last4,address,aadhaar\nA,1,en,1990-01-01,1234,X,123412341234\n"
    assert c.post("/api/customers/upload", files={"file": ("c.csv", bad, "text/csv")}).status_code == 400
    assert c.post("/api/demo/reset").json()["ok"]
