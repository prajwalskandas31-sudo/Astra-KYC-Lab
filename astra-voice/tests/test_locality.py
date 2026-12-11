"""'Auto (by location)': the call language picked from the customer's PIN code, city or landline."""

import pytest
from fastapi.testclient import TestClient

from server import dialogue, locality
from server.main import app


@pytest.mark.parametrize("address,phone,lang", [
    ("Flat 4, FC Road, Shivajinagar, 411005", "+91 98200 00000", "mr"),      # PIN -> Maharashtra
    ("12 Park Street, 700016", "", "bn"),
    ("MG Road, 682016", "", "ml"),                                         # 682 -> Kerala
    ("Sector 17, 160017", "", "pa"),                                       # 160 -> Chandigarh
    ("Station Road, 380001", "", "gu"),
    ("Saheed Nagar, 751007", "", "or"),
    ("Anna Salai, 600002", "", "ta"),
    ("Kukatpally, 500072", "", "te"),
    ("Hazratganj, 226001", "", "hi"),
    ("14 Station Road, Hubli, Karnataka", "", "kn"),                       # no PIN: place name
    ("12 Linking Road, Bandra, Mumbai, Maharashtra", "", "mr"),
    ("TC 12/345, Thiruvananthapuram", "", "ml"),
    ("House 9, Model Town, Ludhiana", "", "pa"),
    ("21 Lake Road, Kolkata", "", "bn"),
    ("Plot 3, Unit 4, Bhubaneswar", "", "or"),
    ("House 2", "+91 20 2612 3456", "mr"),                                 # landline STD 020 Pune
    ("House 2", "044-2811-2233", "ta"),                                    # STD 044 Chennai
])
def test_guess(address, phone, lang):
    got, why = locality.guess(address, phone)
    assert got == lang, why


def test_pin_code_beats_place_name_and_last_place_wins():
    assert locality.guess("Pune Bakery, Koramangala, Bengaluru 560034")[0] == "kn"
    assert locality.guess("Gandhinagar Colony, Hubli, Karnataka")[0] == "kn"


def test_mobile_numbers_give_no_location():
    lang, why = locality.guess("House 2", "+91 98450 11223")
    assert lang == locality.FALLBACK and "unknown" in why


def test_area_without_supported_language_falls_back():
    lang, why = locality.guess("Panaji, 403001")
    assert lang == locality.FALLBACK and "Goa" in why


def test_auto_greeting_offers_to_switch():
    cust = {"name": "Asha", "language": "mr", "lang_auto": True, "lang_source": "Marathi, chosen automatically",
            "date_of_birth": "1990-03-15", "pan_last4": "4821", "address": "Pune"}
    state, first = dialogue.start(cust, {"name": "Astra Finance"})
    assert "say its name" in first["en"] and state["lang_source"].startswith("Marathi")
    _, plain = dialogue.start({**cust, "lang_auto": False}, {"name": "Astra Finance"})
    assert "say its name" not in plain["en"]


def test_auto_call_through_api():
    with TestClient(app) as c:
        assert c.post("/api/auth/login", json={"username": "admin", "password": "test-admin-password"}).status_code == 200
        c.headers.update({"X-Astra": "1"})
        cust = next(x for x in c.get("/api/customers").json() if x["name"] == "Arjun Mehta")   # Bandra, Mumbai
        r = c.post("/api/calls", json={"customer_id": cust["id"], "language": "auto"}).json()
        assert r["lang"] == "mr" and "Maharashtra" in r["lang_source"]
        # the customer can switch straight away
        r2 = c.post(f"/api/calls/{r['call_id']}/turn", json={"text": "English please"}).json()
        assert r2["lang"] == "en"
        rec = c.get(f"/api/calls/{r['call_id']}").json()
        assert rec["language_source"].startswith("Marathi")
