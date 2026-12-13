""""Option 1" with no form uploaded used to repeat the same menu (it sounded as if Astra had not heard). Gemini:
one budget per key (no 429s from many organisations sharing it), a broken model name never stops the turn, and
Gemini listens as backup speech recognition when Sarvam hears no words (never at secret steps)."""

import asyncio
import json

import httpx
import pytest

from server import exotel_stream as xs
from server import form_agent as fa
from server import llm, main, providers
from tests.test_api import client
from tests.test_exotel_breakit import Fake, FakeWS, greeted
from tests.test_phone_speech_and_pitch import soft
from tests.test_twilio_stream import twilio_start

KN = {"name": "Ravi", "language": "kn", "date_of_birth": "1990-01-15", "pan_last4": "4821", "address": "x"}
BIZ = {"name": "Test Bank", "otp": False, "helper_check": False}
FORM = {"id": "f1", "title": "Account opening", "serial": "1",
        "fields": [{"n": 1, "label": "Name", "section": "", "kind": "full_name", "options": []}]}


# ------------------------------------------------------------------ no form uploaded
def test_with_no_form_uploaded_a_known_customer_goes_straight_to_the_kyc_call():
    s, utt = fa.start(KN, BIZ, [])
    assert s["step"] == "consent" and s.get("flow") != "form"
    assert "no form is ready" in utt["en"] and "Option 1" not in utt["en"]


def test_with_no_form_uploaded_an_unknown_caller_is_handed_to_staff():
    s, utt = fa.start({"name": "", "language": "kn"}, BIZ, [])
    assert s["ended"] and s["status"] == "Needs human" and "Option 1" not in utt["en"]


@pytest.mark.parametrize("said", ["ಆಯ್ಕೆ ೧", "ಆಯ್ಕೆ ಒಂದು", "ಮೊದಲನೆಯದು", "option one"])
def test_choosing_forms_when_none_is_uploaded_moves_on_instead_of_repeating_the_menu(said):
    s, _ = fa.start(KN, BIZ, [FORM])      # a form existed when the call began, then was taken down
    s, utt, note = fa.handle(s, KN, BIZ, [], said)
    assert "Option 1, filling a form" not in utt["en"], note
    assert s["step"] == "consent" and "no form is ready" in utt["en"]


@pytest.mark.parametrize("said,step", [("ಮೊದಲನೆಯದು", "form_fill"), ("ಎರಡನೆಯದು", "consent"),
                                       ("ಆಯ್ಕೆ ಒಂದು", "form_fill"), ("ಆಯ್ಕೆ ೨", "consent")])
def test_first_and_second_in_kannada_pick_the_menu_option(said, step):
    s, _ = fa.start(KN, BIZ, [FORM])
    s, _, note = fa.handle(s, KN, BIZ, [FORM], said)
    assert s["step"] == step, note


# ------------------------------------------------------------------ Gemini: shared budget, broken models
def test_every_organisation_using_one_gemini_key_shares_one_budget():
    a, b = llm.GeminiBrain("Bank A", "key-1"), llm.GeminiBrain("Bank B", "key-1")
    c = llm.GeminiBrain("Bank C", "key-2")
    m = llm.GEMINI_MODEL
    assert a.budgets[m] is b.budgets[m] and a.budgets[m] is not c.budgets[m]
    for _ in range(llm.GEMINI_RPM):
        assert a._reserve(set()) == m or True
    assert not a.budgets[m].available(__import__("time").monotonic())
    assert b._reserve({x for x in b.models if x != m}) is None   # B can't go over A's spend on the same key


def _reply(model_ok):
    good = {"intent": "side_reply", "reply": "Sure.", "reply_roman": "Sure.", "reply_en": "Sure.",
            "asks_to_continue": False, "mood": "calm"}

    def post(url, json=None, timeout=None):
        req = httpx.Request("POST", url)
        if model_ok not in url:
            return httpx.Response(404, json={"error": {"message": "models/x is not found"}}, request=req)
        return httpx.Response(200, json={"candidates": [{"finishReason": "STOP", "content": {"parts": [
            {"text": __import__("json").dumps(good)}]}}]}, request=req)
    return post


def test_an_unknown_model_name_does_not_stop_the_turn_and_is_rested():
    brain = llm.GeminiBrain("Bank", "key-404")
    ok = brain.models[1]
    brain.http.post = _reply(ok)
    data = brain.converse({"lang": "en", "mode": "kyc", "step": "dob", "said": "who is calling", "history": []})
    assert data and data["reply_en"] == "Sure."
    assert brain.budgets[brain.models[0]].blocked_until > __import__("time").monotonic() + 3000


def test_a_model_that_refuses_the_thinking_setting_is_asked_without_it():
    brain = llm.GeminiBrain("Bank", "key-400")
    seen = []

    def post(url, json=None, timeout=None):
        seen.append("thinkingConfig" in json["generationConfig"])
        req = httpx.Request("POST", url)
        if "thinkingConfig" in json["generationConfig"]:
            return httpx.Response(400, json={"error": {"message": "thinking level is not supported"}}, request=req)
        return _reply(brain.models[0])(url, json, timeout)
    brain.http.post = post
    brain.models = brain.models[:1]
    brain.converse({"lang": "en", "mode": "kyc", "step": "dob", "said": "hello there", "history": []})
    data = brain.converse({"lang": "en", "mode": "kyc", "step": "dob", "said": "who are you", "history": []})
    assert data and seen[0] is True and seen[-1] is False


# ------------------------------------------------------------------ Gemini as backup speech recognition
@pytest.fixture
def gemini_hears(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-test")
    monkeypatch.delenv("STT_BACKUP", raising=False)
    calls = []

    def post(url, json=None, headers=None, timeout=None):
        calls.append(json)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "ಆಯ್ಕೆ ಒಂದು"}]}}]},
                              request=httpx.Request("POST", url))
    monkeypatch.setattr(httpx, "post", post)
    return calls


def test_backup_recognition_is_off_at_secret_steps_and_when_switched_off(gemini_hears, monkeypatch):
    assert llm.stt_backup_on("menu") and llm.stt_backup_on("dob")
    for step in ("otp", "pan", "astra_id", "ask_detail"):
        assert not llm.stt_backup_on(step)
    monkeypatch.setenv("STT_BACKUP", "off")
    assert not llm.stt_backup_on("menu")


def test_gemini_writes_down_what_sarvam_missed(gemini_hears):
    assert llm.gemini_transcribe(b"RIFF" + b"\0" * 9000, "audio/wav", "kn") == "ಆಯ್ಕೆ ಒಂದು"
    part = gemini_hears[0]["contents"][0]["parts"]
    assert part[0]["inlineData"]["mimeType"] == "audio/wav" and "Kannada" in part[1]["text"]


def test_on_a_phone_call_the_backup_hears_when_sarvam_returns_nothing(gemini_hears):
    fake = Fake(stt_text="")
    fake.first = xs.Reply(text="Hello.", lang="kn", wait=2, step="menu")
    hooks = fake.hooks()
    hooks.stt_backup = main._exotel_stt_backup

    async def go():
        ws = FakeWS()
        s = xs.Session(ws, hooks, {}, dialect="twilio")
        task = asyncio.create_task(s.run())
        ws.push(twilio_start("call-1", "t"))
        await greeted(ws)
        out = await s._hear(soft(900, 4000))
        ws.push({"event": "stop", "streamSid": "MZ1", "stop": {}})
        await asyncio.wait_for(task, 5)
        return out
    assert asyncio.run(go()) == "ಆಯ್ಕೆ ಒಂದು"


def test_on_a_phone_call_the_backup_never_hears_a_pan_answer(gemini_hears):
    fake = Fake(stt_text="")
    fake.first = xs.Reply(text="PAN?", lang="kn", wait=2, step="pan")
    hooks = fake.hooks()
    hooks.stt_backup = main._exotel_stt_backup

    async def go():
        ws = FakeWS()
        s = xs.Session(ws, hooks, {}, dialect="twilio")
        task = asyncio.create_task(s.run())
        ws.push(twilio_start("call-1", "t"))
        await greeted(ws)
        out = await s._hear(soft(900, 4000))
        ws.push({"event": "stop", "streamSid": "MZ1", "stop": {}})
        await asyncio.wait_for(task, 5)
        return out
    assert asyncio.run(go()) == "" and not gemini_hears


def test_in_the_browser_the_backup_hears_when_sarvam_returns_nothing(gemini_hears, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "sk-test")

    async def sarvam(data, name, mime, lang):
        return {"transcript": "", "lang": "kn"}
    monkeypatch.setattr(providers, "sarvam_stt", sarvam)
    c = client()
    cust = next(x for x in c.get("/api/customers").json() if x["name"] == "Ramesh Kumar")
    cid = c.post("/api/calls", json={"customer_id": cust["id"]}).json()["call_id"]
    r = c.post("/api/stt", data={"lang": "kn", "call_id": cid},
               files={"audio": ("a.webm", b"\x1a\x45\xdf\xa3" + b"\0" * 9000, "audio/webm")})
    assert r.status_code == 200 and r.json()["transcript"] == "ಆಯ್ಕೆ ಒಂದು" and r.json()["backup"] is True
