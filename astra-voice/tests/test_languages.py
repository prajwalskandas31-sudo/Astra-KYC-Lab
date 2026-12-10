"""Marathi, Bengali, Gujarati, Malayalam, Punjabi and Odia (server/langs/): lines, understanding, full calls."""

import string

import pytest

from server import brain, dialogue, nlu, prompts
from server.langs import CALL_LANG, MODULES

NEW = [m.CODE for m in MODULES]
BIZ = {"name": "Astra Finance", "otp": False, "helper_check": False}


def in_call(lang):
    """Run the check as if on a call in `lang` (as dialogue.Call.handle does)."""
    class _Ctx:
        def __enter__(self):
            self.t = CALL_LANG.set(lang)

        def __exit__(self, *a):
            CALL_LANG.reset(self.t)
    return _Ctx()


def _fields(s):
    return sorted({f for _, f, _, _ in string.Formatter().parse(s) if f})


# ------------------------------------------------------------------ lines
@pytest.mark.parametrize("lang", NEW)
def test_every_line_present_with_same_placeholders(lang):
    assert lang in prompts.LANGS and lang in prompts.LANG_NAMES and lang in prompts.REVIEW
    for key, by_lang in prompts.P.items():
        native, roman = by_lang[lang]
        en = by_lang["en"][0]
        assert native and roman, (lang, key)
        assert _fields(native) == _fields(en) == _fields(roman), (lang, key)
        assert line_ok(key, lang)


def line_ok(key, lang):
    u = prompts.line(key, lang, name="Asha", business="Astra Finance", value="X")
    return u["text"] and u["roman"] and u["en"] and u["clauses"]


@pytest.mark.parametrize("lang", NEW)
def test_native_and_roman_have_same_sentences(lang):
    """Same sentence count, so barge-in can resume the exact sentence that was cut."""
    split = prompts._SENTENCE.split
    for key, by_lang in prompts.P.items():
        native, roman = by_lang[lang]
        assert len(split(native.strip())) == len(split(roman.strip())), (lang, key)


def test_dates_spoken_in_each_language():
    d = prompts.format_date(15, 3, 1990)
    assert d["mr"] == "15 मार्च 1990" and d["ml"] == "15 മാർച്ച് 1990" and d["or"] == "15 ମାର୍ଚ୍ଚ 1990"


# ------------------------------------------------------------------ understanding
@pytest.mark.parametrize("lang,text,expected", [
    ("mr", "होय, बरोबर आहे", "yes"), ("mr", "नाही", "no"), ("mr", "हो", "yes"),
    ("bn", "হ্যাঁ, ঠিক আছে", "yes"), ("bn", "না", "no"), ("bn", "ভুল", "no"),
    ("gu", "હા, બરાબર", "yes"), ("gu", "ના", "no"), ("gu", "ખોટું છે", "no"),
    ("ml", "അതെ", "yes"), ("ml", "ശരിയല്ല", "no"), ("ml", "എനിക്ക് അറിയില്ല", "no"),
    ("pa", "ਹਾਂ ਜੀ", "yes"), ("pa", "ਨਹੀਂ", "no"), ("pa", "ਗ਼ਲਤ", "no"), ("pa", "ਗਲਤ", "no"),
    ("or", "ହଁ", "yes"), ("or", "ନାହିଁ", "no"), ("or", "ଠିକ୍ ନୁହେଁ", "no"),
])
def test_yes_no(lang, text, expected):
    with in_call(lang):
        assert nlu.yes_no(text) == expected


def test_scoped_words_only_count_in_their_language():
    # Marathi "हो" = yes; Hindi "हो" = "are" (as in "aap kaun ho")
    with in_call("mr"):
        assert nlu.yes_no("हो") == "yes"
    with in_call("hi"):
        assert nlu.yes_no("हो") is None
    # Marathi "don" = 2, but only on a Marathi call
    with in_call("mr"):
        assert nlu.digit_string("ek don teen char") == "1234"
    with in_call("hi"):
        assert nlu.digit_string("I don't know") == ""


@pytest.mark.parametrize("lang,text", [
    ("mr", "पंधरा मार्च एकोणीसशे नव्वद"), ("mr", "१५ मार्च १९९०"),
    ("bn", "পনেরো মার্চ উনিশশো নব্বই"), ("bn", "১৫/০৩/১৯৯০"),
    ("gu", "પંદર માર્ચ ઓગણીસો નેવું"), ("gu", "૧૫ માર્ચ ૧૯૯૦"),
    ("ml", "പതിനഞ്ച് മാർച്ച് ആയിരത്തി തൊള്ളായിരത്തി തൊണ്ണൂറ്"), ("ml", "൧൫ മാർച്ച് ൧൯൯൦"),
    ("pa", "ਪੰਦਰਾਂ ਮਾਰਚ ਉੱਨੀ ਸੌ ਨੱਬੇ"), ("pa", "੧੫ ਮਾਰਚ ੧੯੯੦"),
    ("or", "ପନ୍ଦର ମାର୍ଚ୍ଚ ଉଣେଇଶ ଶହ ନବେ"), ("or", "୧୫ ମାର୍ଚ୍ଚ ୧୯୯୦"),
])
def test_date_of_birth_native_words_and_digits(lang, text):
    with in_call(lang):
        assert nlu.check_dob(text, "1990-03-15")[0] == "match", text


@pytest.mark.parametrize("lang,text,digits", [
    ("mr", "चार आठ दोन एक", "4821"), ("bn", "চার আট দুই এক", "4821"), ("gu", "ચાર આઠ બે એક", "4821"),
    ("ml", "നാല് എട്ട് രണ്ട് ഒന്ന്", "4821"), ("pa", "ਚਾਰ ਅੱਠ ਦੋ ਇੱਕ", "4821"), ("or", "ଚାରି ଆଠ ଦୁଇ ଏକ", "4821"),
    ("ml", "ഇരുപത്തിയൊന്ന്", "21"), ("ml", "രണ്ടായിരത്തി അഞ്ച്", "2005"), ("pa", "ਦੋ ਹਜ਼ਾਰ ਪੰਜ", "2005"),
    ("bn", "এক দুই তিন নয়", "1239"),   # নয় = 9 here; on its own it is "no"
])
def test_numbers(lang, text, digits):
    with in_call(lang):
        assert nlu.digit_string(text) == digits


@pytest.mark.parametrize("text,lang", [
    ("मराठीत बोला", "mr"), ("বাংলায় বলুন", "bn"), ("ગુજરાતીમાં બોલો", "gu"), ("മലയാളത്തിൽ സംസാരിക്കൂ", "ml"),
    ("ਪੰਜਾਬੀ ਵਿੱਚ ਗੱਲ ਕਰੋ", "pa"), ("ଓଡ଼ିଆରେ କୁହନ୍ତୁ", "or"), ("speak in odia", "or"), ("bengali please", "bn"),
])
def test_requested_language(text, lang):
    assert nlu.requested_lang(text) == lang


def test_hindi_or_marathi_is_decided_by_marker_words():
    assert nlu.detect_lang("माझे नाव काय आहे", "hi") == "mr"
    assert nlu.detect_lang("मेरा नाम क्या है", "mr") == "hi"
    assert nlu.detect_lang("ठीक", "mr") == "mr"      # unclear: keep the call's language
    assert nlu.detect_lang("ठीक", "hi") == "hi"
    assert nlu.detect_lang("আমার নাম আশা", "en") == "bn"
    assert nlu.detect_lang("എന്റെ പേര്", "en") == "ml"


@pytest.mark.parametrize("lang,stop,later,slow,human", [
    ("mr", "कॉल बंद करा", "नंतर कॉल करा", "हळू बोला", "माणसाशी बोलायचे आहे"),
    ("bn", "কল বন্ধ করুন", "পরে ফোন করুন", "আস্তে বলুন", "একজন মানুষের সাথে কথা বলতে চাই"),
    ("gu", "બંધ કરો", "પછી કૉલ કરો", "ધીમે બોલો", "કોઈ માણસ સાથે વાત કરવી છે"),
    ("ml", "നിർത്തൂ", "പിന്നെ വിളിക്കൂ", "പതുക്കെ പറയൂ", "ഒരു ജീവനക്കാരനോട് സംസാരിക്കണം"),
    ("pa", "ਕਾਲ ਬੰਦ ਕਰੋ", "ਬਾਅਦ ਵਿੱਚ ਕਾਲ ਕਰੋ", "ਹੌਲੀ ਬੋਲੋ", "ਕਿਸੇ ਬੰਦੇ ਨਾਲ ਗੱਲ ਕਰਾਓ"),
    ("or", "ବନ୍ଦ କରନ୍ତୁ", "ପରେ କଲ୍ କରନ୍ତୁ", "ଧୀରେ କୁହନ୍ତୁ", "ଜଣେ କର୍ମଚାରୀଙ୍କ ସହ କଥା ହେବି"),
])
def test_control_requests(lang, stop, later, slow, human):
    with in_call(lang):
        assert nlu.wants_stop(stop)
        assert nlu.wants_callback(later)
        assert nlu.wants_slower(slow)
        assert nlu.wants_human(human)


@pytest.mark.parametrize("lang,text,topic", [
    ("mr", "तुम्ही कसे आहात", "how_are_you"), ("bn", "আপনি কেমন আছেন", "how_are_you"),
    ("gu", "તમે કેમ છો", "how_are_you"), ("ml", "സുഖമാണോ", "how_are_you"),
    ("pa", "ਕੀ ਹਾਲ ਹੈ", "how_are_you"), ("or", "ଆପଣ କେମିତି ଅଛନ୍ତି", "how_are_you"),
    ("ml", "ഫീസ് എത്ര", "cost"), ("pa", "ਧੰਨਵਾਦ", "thanks"),
])
def test_everyday_questions(lang, text, topic):
    with in_call(lang):
        assert brain.topic(text) == topic


def test_moods():
    with in_call("or"):
        assert brain.mood("ମୁଁ ହସ୍ପିଟାଲରେ ଅଛି") == "sad"
    with in_call("pa"):
        assert brain.mood("ਮੈਨੂੰ ਗੁੱਸਾ ਆ ਰਿਹਾ") == "angry"
    with in_call("ml"):
        assert brain.mood("എനിക്ക് മനസ്സിലായില്ല") == "confused"


@pytest.mark.parametrize("text,intent", [
    ("ਤੁਸੀਂ ਕੌਣ ਹੋ?", "identity"), ("നിങ്ങൾ ആരാണ്", "identity"), ("আপনি কি রোবট", "identity"),
    ("આ ફ્રોડ છે?", "purpose"), ("ଅପେକ୍ଷା କରନ୍ତୁ", "wait"),
])
def test_side_remarks(text, intent):
    assert nlu.side_intent(text) == intent


# ------------------------------------------------------------------ full calls
YES_ = {"mr": "होय", "bn": "হ্যাঁ", "gu": "હા", "ml": "അതെ", "pa": "ਹਾਂ ਜੀ", "or": "ହଁ"}
DOB = {"mr": "पंधरा मार्च एकोणीसशे नव्वद", "bn": "পনেরো মার্চ উনিশশো নব্বই", "gu": "પંદર માર્ચ ઓગણીસો નેવું",
       "ml": "പതിനഞ്ച് മാർച്ച് ആയിരത്തി തൊള്ളായിരത്തി തൊണ്ണൂറ്", "pa": "ਪੰਦਰਾਂ ਮਾਰਚ ਉੱਨੀ ਸੌ ਨੱਬੇ",
       "or": "ପନ୍ଦର ମାର୍ଚ୍ଚ ଉଣେଇଶ ଶହ ନବେ"}
PAN = {"mr": "चार आठ दोन एक", "bn": "চার আট দুই এক", "gu": "ચાર આઠ બે એક", "ml": "നാല് എട്ട് രണ്ട് ഒന്ന്",
       "pa": "ਚਾਰ ਅੱਠ ਦੋ ਇੱਕ", "or": "ଚାରି ଆଠ ଦୁଇ ଏକ"}


@pytest.mark.parametrize("lang", NEW)
def test_full_call_in_language(lang):
    cust = {"name": "Asha Rao", "language": lang, "date_of_birth": "1990-03-15", "pan_last4": "4821",
            "address": "21 MG Road"}
    state, first = dialogue.start(cust, BIZ)
    assert state["lang"] == lang and first["text"] == prompts.join(first)["text"]
    for text in (YES_[lang], DOB[lang], PAN[lang], YES_[lang], YES_[lang]):
        state, utt, note = dialogue.handle(state, cust, BIZ, text)
        assert state["lang"] == lang, (text, note)
    assert state["ended"], state["step"]
    assert utt["text"] == prompts.line("closing_ok", lang, name="Asha Rao", business="Astra Finance")["text"]
