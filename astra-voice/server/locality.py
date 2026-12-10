"""Pick a call language from where the customer lives ("Auto (by location)").

Like the network's "the number you are calling is busy" message, which you hear in
the local language, Astra can greet a customer in the language of their area.

Where the location comes from, most reliable first:
  1. PIN code in the address (411001 -> Maharashtra -> Marathi)
  2. City or state name in the address ("..., Kochi" -> Malayalam)
  3. Landline STD code of the phone number (+91 20 ... -> Pune -> Marathi)

Mobile numbers are NOT used: since nationwide number portability, a mobile prefix only
says where the number was first issued, not where the person lives. (The network's
own announcements use the operator's live circle data, which a business can't see.)

A guess is only a starting point: Astra tells the customer they can switch by saying
a language's name, and switches automatically if they answer in another language.
"""

import os
import re

FALLBACK = os.getenv("ASTRA_AUTO_LANGUAGE_FALLBACK", "en")   # when nothing says where the customer is

# ---------------------------------------------------------------- 1. PIN code -> state -> language
# First 3 digits where a state is an exception inside a 2-digit range.
_PIN3 = {
    "160": ("Chandigarh", "pa"), "403": ("Goa", None), "605": ("Puducherry", "ta"), "682": ("Kerala", "ml"),
    "737": ("Sikkim", None), "744": ("Andaman and Nicobar", None), "194": ("Ladakh", "hi"),
    "246": ("Uttarakhand", "hi"), "247": ("Uttarakhand", "hi"), "248": ("Uttarakhand", "hi"),
    "249": ("Uttarakhand", "hi"), "262": ("Uttarakhand", "hi"), "263": ("Uttarakhand", "hi"),
}
_PIN2 = {}
for _prefixes, _state, _lang in [
    ("11", "Delhi", "hi"), ("12 13", "Haryana", "hi"), ("14 15 16", "Punjab", "pa"), ("17", "Himachal Pradesh", "hi"),
    ("18 19", "Jammu and Kashmir", "hi"), ("20 21 22 23 24 25 26 27 28", "Uttar Pradesh", "hi"),
    ("30 31 32 33 34", "Rajasthan", "hi"), ("36 37 38 39", "Gujarat", "gu"), ("40 41 42 43 44", "Maharashtra", "mr"),
    ("45 46 47 48", "Madhya Pradesh", "hi"), ("49", "Chhattisgarh", "hi"), ("50", "Telangana", "te"),
    ("51 52 53", "Andhra Pradesh", "te"), ("56 57 58 59", "Karnataka", "kn"), ("60 61 62 63 64", "Tamil Nadu", "ta"),
    ("67 68 69", "Kerala", "ml"), ("70 71 72 73 74", "West Bengal", "bn"), ("75 76 77", "Odisha", "or"),
    ("78", "Assam", None), ("79", "North East", None), ("80 81 82 83 84 85", "Bihar / Jharkhand", "hi"),
]:
    for _p in _prefixes.split():
        _PIN2[_p] = (_state, _lang)

_PIN = re.compile(r"(?<!\d)([1-8]\d{2})\s?(\d{3})(?!\d)")

# ---------------------------------------------------------------- 2. place names
_PLACES = {
    "mr": "maharashtra mumbai bombay pune poona nagpur nashik thane aurangabad kolhapur solapur sangli satara "
          "navi-mumbai amravati latur nanded ahmednagar jalgaon महाराष्ट्र मुंबई पुणे नागपूर नाशिक",
    "kn": "karnataka bengaluru bangalore mysuru mysore hubli hubballi dharwad mangaluru mangalore belagavi belgaum "
          "mandya davanagere shivamogga shimoga tumakuru kalaburagi ballari ಕರ್ನಾಟಕ ಬೆಂಗಳೂರು ಮೈಸೂರು",
    "ta": "tamil-nadu tamilnadu chennai madras coimbatore madurai trichy tiruchirappalli salem tirunelveli vellore "
          "erode thanjavur puducherry pondicherry தமிழ்நாடு சென்னை மதுரை",
    "te": "telangana andhra-pradesh andhra hyderabad secunderabad warangal vijayawada visakhapatnam vizag guntur "
          "tirupati nellore kurnool karimnagar rajahmundry తెలంగాణ హైదరాబాద్ ఆంధ్ర",
    "ml": "kerala kochi cochin ernakulam thiruvananthapuram trivandrum kozhikode calicut thrissur kollam kannur "
          "alappuzha kottayam palakkad malappuram കേരളം കൊച്ചി തിരുവനന്തപുരം",
    "gu": "gujarat ahmedabad surat vadodara baroda rajkot gandhinagar bhavnagar jamnagar junagadh "
          "ગુજરાત અમદાવાદ સુરત",
    "pa": "punjab ludhiana amritsar jalandhar patiala mohali bathinda chandigarh ਪੰਜਾਬ ਲੁਧਿਆਣਾ ਅੰਮ੍ਰਿਤਸਰ",
    "bn": "west-bengal bengal kolkata calcutta howrah siliguri durgapur asansol kharagpur পশ্চিমবঙ্গ কলকাতা",
    "or": "odisha orissa bhubaneswar cuttack rourkela sambalpur berhampur balasore ଓଡ଼ିଶା ଭୁବନେଶ୍ୱର କଟକ",
    "hi": "uttar-pradesh bihar madhya-pradesh rajasthan haryana delhi new-delhi jharkhand chhattisgarh uttarakhand "
          "himachal-pradesh lucknow kanpur patna jaipur bhopal indore noida gurgaon gurugram faridabad ghaziabad "
          "varanasi agra allahabad prayagraj ranchi raipur dehradun gwalior jodhpur udaipur meerut "
          "दिल्ली लखनऊ पटना जयपुर भोपाल",
}
_PLACE_LANG = {w.replace("-", " "): lang for lang, ws in _PLACES.items() for w in ws.split()}
_PLACE_RE = re.compile(r"(?<!\w)(" + "|".join(sorted(map(re.escape, _PLACE_LANG), key=len, reverse=True)) + r")(?!\w)",
                       re.IGNORECASE)

# ---------------------------------------------------------------- 3. landline STD codes
# Only codes starting 1-5: Indian mobile numbers start 6-9, so those can't be told apart from landlines.
_STD = {
    "11": ("Delhi", "hi"), "20": ("Pune", "mr"), "22": ("Mumbai", "mr"), "33": ("Kolkata", "bn"),
    "40": ("Hyderabad", "te"), "44": ("Chennai", "ta"),
    "120": ("Ghaziabad / Noida", "hi"), "124": ("Gurugram", "hi"), "135": ("Dehradun", "hi"), "141": ("Jaipur", "hi"),
    "161": ("Ludhiana", "pa"), "172": ("Chandigarh", "pa"), "175": ("Patiala", "pa"), "181": ("Jalandhar", "pa"),
    "183": ("Amritsar", "pa"), "212": ("Pimpri-Chinchwad", "mr"), "217": ("Solapur", "mr"), "231": ("Kolhapur", "mr"),
    "240": ("Aurangabad", "mr"), "253": ("Nashik", "mr"), "261": ("Surat", "gu"), "265": ("Vadodara", "gu"),
    "278": ("Bhavnagar", "gu"), "281": ("Rajkot", "gu"), "342": ("Bardhaman", "bn"), "343": ("Durgapur", "bn"),
    "353": ("Siliguri", "bn"), "413": ("Puducherry", "ta"), "422": ("Coimbatore", "ta"), "431": ("Tiruchirappalli", "ta"),
    "452": ("Madurai", "ta"), "471": ("Thiruvananthapuram", "ml"), "484": ("Kochi", "ml"), "487": ("Thrissur", "ml"),
    "495": ("Kozhikode", "ml"), "512": ("Kanpur", "hi"), "522": ("Lucknow", "hi"), "542": ("Varanasi", "hi"),
}


def _from_pin(address: str) -> tuple[str, str] | None:
    for a, b in reversed(_PIN.findall(address or "")):   # the PIN code is usually last
        state, lang = _PIN3.get(a) or _PIN2.get(a[:2], (None, None))
        if state:
            return (lang, f"PIN code {a}{b} ({state})") if lang else (None, f"PIN code {a}{b} ({state})")
    return None


def _from_place(address: str) -> tuple[str, str] | None:
    found = list(_PLACE_RE.finditer(address or ""))
    if not found:
        return None
    m = found[-1]                                          # the last place named: "…, Hubli, Karnataka"
    return _PLACE_LANG[m.group(1).lower()], f"address mentions {m.group(1)}"


def _from_phone(phone: str) -> tuple[str, str] | None:
    digits = re.sub(r"\D", "", phone or "")
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if len(digits) != 10 or digits[0] not in "12345":
        return None                                        # a mobile number: no location (number portability)
    for n in (3, 2):
        if digits[:n] in _STD:
            city, lang = _STD[digits[:n]]
            return lang, f"landline STD code 0{digits[:n]} ({city})"
    return None


def guess(address: str, phone: str = "") -> tuple[str, str]:
    """(language, why) for a customer. Falls back to ASTRA_AUTO_LANGUAGE_FALLBACK (default English)."""
    unsupported = None
    for finder, arg in ((_from_pin, address), (_from_place, address), (_from_phone, phone)):
        hit = finder(arg)
        if hit and hit[0]:
            return hit[0], f"from {hit[1]}"
        if hit and not unsupported:
            unsupported = hit[1]
    if unsupported:
        return FALLBACK, f"{unsupported}: no supported local language, so the default"
    return FALLBACK, "location unknown (mobile number, no PIN code or city in the address), so the default"
