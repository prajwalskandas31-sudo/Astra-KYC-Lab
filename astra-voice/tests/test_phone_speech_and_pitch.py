"""Phone speech recognition that holds up on Twilio, the conversation model actually being used, and the finale
pitch features: issue archive, per-application stages, and a workflow step that asks for a detail, checks it and
reads it back. Sarvam, Twilio and the model are all faked."""

import array
import asyncio
import json
import math

import pytest

from server import dialogue, issues, llm, main, workflows
from server import exotel_stream as xs
from server.db import CallIssue, SessionLocal
from tests.test_api import client
from tests.test_exotel_breakit import Fake, FakeWS, greeted, quiet, until
from tests.test_twilio_stream import twilio_start

ME = {"name": "Ravi", "language": "en", "date_of_birth": "1990-01-15", "pan_last4": "4821", "address": "x"}
BIZ = {"name": "Test Bank", "otp": False, "helper_check": False}


def soft(ms, amp, rate=8000):
    n = int(rate * ms / 1000)
    return array.array("h", (int(amp * math.sin(2 * math.pi * 300 * i / rate)) for i in range(n))).tobytes()


def frames(pcm, ms=20, rate=8000):
    size = int(rate * 2 * ms / 1000)
    return [pcm[i:i + size] for i in range(0, len(pcm), size)]


# ------------------------------------------------------------------ hearing the caller on a Twilio line
def test_a_soft_voice_in_twilios_20ms_frames_is_heard_and_not_cut_short():
    """Twilio sends 20 ms frames. The noise floor used to adapt per frame (five times faster than on Exotel's
    100 ms chunks), so quiet syllables mid-sentence soon stopped counting as speech."""
    lis = xs.Listener(8000, xs.TWILIO_MIN_LEVEL)
    got = None
    line_noise = soft(400, 60)
    # a soft caller: loud-ish syllables with softer stretches in between, about 1.6 s long
    sentence = b"".join(soft(180, 900) + soft(220, 380) for _ in range(4))
    for f in frames(line_noise + sentence + quiet(1200)):
        got = lis.feed(f) or got
    assert got is not None, "the soft-spoken answer was never heard"
    assert len(got) / 2 / 8000 >= 1.5, "the answer was cut short"


def test_the_noise_floor_learns_at_the_same_speed_whatever_the_frame_size():
    a, b = xs.Listener(8000), xs.Listener(8000)
    noise = soft(1000, 300)
    for f in frames(noise, 20):
        a.loud(f)
    for f in frames(noise, 100):
        b.loud(f)
    assert abs(a.noise - b.noise) / b.noise < 0.1


def test_quiet_phone_audio_is_raised_and_sent_at_16khz():
    pcm = soft(500, 1000)
    out, rate = xs.for_stt(pcm, 8000)
    assert rate == 16000 and len(out) == 2 * len(pcm)
    assert xs.rms(out) > 3 * xs.rms(pcm)
    loud = soft(500, 30000)
    assert xs.rms(xs.for_stt(loud, 16000)[0]) == pytest.approx(xs.rms(loud), rel=0.01)   # never made louder


def _session_turn(fake, dialect="twilio"):
    async def go():
        ws = FakeWS()
        s = xs.Session(ws, fake.hooks(), {}, dialect=dialect)
        task = asyncio.create_task(s.run())
        ws.push(twilio_start("call-1", "t") if dialect == "twilio" else {"event": "start", "stream_sid": "s1",
                "start": {"stream_sid": "s1", "media_format": {"encoding": "audio/x-raw", "sample_rate": "8000"}}})
        await greeted(ws)
        out = await s._hear(soft(900, 4000))
        if not task.done():
            ws.push({"event": "stop", "streamSid": "MZ1", "stop": {}})
        await asyncio.wait_for(task, 5)
        return out, s
    return asyncio.run(go())


def test_a_passing_speech_to_text_error_is_retried():
    fake = Fake(stt_text="yes")
    real = fake.stt
    fails = {"n": 1}

    async def flaky(wav, lang):
        if fails["n"]:
            fails["n"] -= 1
            raise RuntimeError("Sarvam 503")
        return await real(wav, lang)
    fake.stt = flaky
    text, _ = _session_turn(fake)
    assert text == "yes"


def test_nothing_heard_in_the_calls_language_is_tried_once_with_language_detection():
    fake = Fake()
    asked = []

    async def stt(wav, lang):
        asked.append(lang)
        return "" if lang else "yes"
    fake.stt = stt
    fake.first = xs.Reply(text="Hello.", lang="kn", wait=2)
    text, _ = _session_turn(fake)
    assert text == "yes" and asked == ["kn", None]


def test_a_twilio_call_whose_recogniser_keeps_failing_falls_back_to_twilios_own():
    fake = Fake()
    fake.stt_error = RuntimeError("Sarvam down")

    async def go():
        ws = FakeWS()
        s = xs.Session(ws, fake.hooks(), {}, dialect="twilio")
        task = asyncio.create_task(s.run())
        ws.push(twilio_start("call-1", "t"))
        await greeted(ws)
        await s._hear(soft(900, 4000))
        assert not s.closed                               # one bad utterance: keep going
        await s._hear(soft(900, 4000))
        await asyncio.wait_for(task, 5)
        return s
    s = asyncio.run(go())
    assert s.closed and fake.ends == [xs.VOICE_FAILED]   # the <Redirect> then carries on with <Gather>


def test_a_correct_answer_with_a_low_phone_confidence_score_is_used():
    s, _ = dialogue.start(ME, BIZ)
    s, _, _ = dialogue.handle(s, ME, BIZ, "yes", confidence=0.9)
    s, _, note = dialogue.handle(s, ME, BIZ, "15 January 1990", confidence=0.25)
    assert s["step"] == "confirm_name", note


def test_consent_still_needs_a_confident_yes():
    s, _ = dialogue.start(ME, BIZ)
    s, _, note = dialogue.handle(s, ME, BIZ, "yes", confidence=0.2)
    assert s["step"] == "consent" and "Low recognition confidence" in note


# ------------------------------------------------------------------ the conversation model is really used
def test_a_saved_groq_key_is_used_without_also_setting_astra_llm(monkeypatch):
    monkeypatch.delenv("ASTRA_LLM", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    st = llm.status()
    assert st["provider"] == "groq" and st["active"] and st["model"] == llm.GROQ_MODEL
    monkeypatch.setenv("ASTRA_LLM", "auto")
    assert llm.status()["provider"] == "groq"


def test_astra_llm_off_with_a_key_saved_says_why_the_model_is_not_called(monkeypatch):
    monkeypatch.setenv("ASTRA_LLM", "off")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    st = llm.status()
    assert not st["active"] and any("never used" in w for w in st["warnings"])


def test_no_key_at_all_means_offline_answers(monkeypatch):
    monkeypatch.delenv("ASTRA_LLM", raising=False)
    for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert llm.status()["active"] is False and llm.current("x") is None


# ------------------------------------------------------------------ 1. issue archive
def test_masking_hides_ids_account_numbers_otps_and_pins():
    out = issues.mask("my aadhaar 1234 5678 9012, account 5566778899, otp 4321")
    assert "1234 5678 9012" not in out and "5566778899" not in out and "4321" not in out
    assert "8899" in issues.mask("account 5566778899", keep=4, limit=None)


def _issues(cid):
    with SessionLocal() as db:
        return [(i.kind, i.step, i.snippet) for i in db.query(CallIssue).filter(CallIssue.call_id == cid)]


def test_call_problems_go_to_the_issue_archive_with_masked_snippets():
    c = client()
    cust = next(x for x in c.get("/api/customers").json() if x["name"] == "Ramesh Kumar")
    cid = c.post("/api/calls", json={"customer_id": cust["id"]}).json()["call_id"]
    for text in ("ಹೌದು", "ಇಲ್ಲ", "ನನಗೆ ಅರ್ಥವಾಗಲಿಲ್ಲ", "blue sky 5566778899", "cloud rain"):
        c.post(f"/api/calls/{cid}/turn", json={"text": text, "confidence": 0.9})
    c.post(f"/api/calls/{cid}/hangup")
    got = _issues(cid)
    kinds = {k for k, _, _ in got}
    assert {"not_understood", "re_ask", "hangup_mid_flow"} <= kinds, got
    assert all("5566778899" not in (s or "") for _, _, s in got)
    assert all(step for _, step, _ in got)

    d = c.get("/api/issues?days=7").json()
    g = next(x for x in d["groups"] if x["step"] == "dob" and x["lang"] == "kn")
    assert g["count"] >= 2 and "re_ask" in g["kinds"]
    assert d["kinds"]["re_ask"] and any(r["call_id"] == cid for r in d["recent"])


def test_a_handoff_is_archived():
    c = client()
    cust = next(x for x in c.get("/api/customers").json() if x["name"] == "Ramesh Kumar")
    cid = c.post("/api/calls", json={"customer_id": cust["id"]}).json()["call_id"]
    c.post(f"/api/calls/{cid}/turn", json={"text": "I want to talk to a person", "confidence": 0.9})
    assert "handoff" in {k for k, _, _ in _issues(cid)}


def test_the_archive_is_kept_from_people_without_the_review_right():
    from tests.test_access import admin, invite_and_join, new_org
    org = new_org()
    boss, _, _ = invite_and_join(admin(), "org_admin", org)
    agent, _, _ = invite_and_join(boss, "agent", org)
    assert agent.get("/api/issues").status_code == 403
    assert boss.get("/api/issues").json()["total"] == 0   # only their own organisation's calls


# ------------------------------------------------------------------ 2. where each application stands
def test_each_application_has_a_stage_and_the_dashboard_counts_them():
    assert main._stage("Pending", True, None) == "in_progress"
    assert main._stage("Pending", False, "staff") == "queued"
    assert main._stage("No answer", False, "no_answer") == "callback_booked"
    assert main._stage("Completed", False, None) == "completed"
    assert main._stage("Needs human", False, None) == "handed_off"
    assert main._stage("Refused", False, None) == "stopped"
    c = client()
    d = c.get("/api/dashboard").json()
    assert set(d["stages"]) == set(main.STAGES) and sum(d["stages"].values()) == d["customers"]
    assert all("stage" in x for x in c.get("/api/customers").json())


# ------------------------------------------------------------------ 3/4. ask a detail, check it, read it back
def _loan(c):
    wf = c.post("/api/workflows", json={"name": "Loan check (test)", "template": "loan_application"}).json()
    assert workflows.validate(wf["graph"]) == []
    return wf


def test_account_number_read_back_with_one_correction_kannada_call_masked_everywhere():
    c = client()
    wf = _loan(c)
    cust = next(x for x in c.get("/api/customers").json() if x["name"] == "Ramesh Kumar")   # a Kannada customer
    r = c.post("/api/calls", json={"customer_id": cust["id"], "flow": f"flow:{wf['id']}"}).json()
    cid = r["call_id"]
    assert r["lang"] == "kn"

    def say(t):
        return c.post(f"/api/calls/{cid}/turn", json={"text": t, "confidence": 0.9}).json()
    say("ಹೌದು")
    say("12 ಜೂನ್ 1978")
    out = say("5 5 6 6 7 7 8 8 9 0")
    assert out["step"] == "ask_detail" and "5 5 6 6 7 7 8 8 9 0" in out["say"]["text"]    # spoken in full
    out = say("ಇಲ್ಲ, 5 5 6 6 7 7 8 8 9 9")                                                  # one correction
    assert "5 5 6 6 7 7 8 8 9 9" in out["say"]["text"]
    say("ಹೌದು")
    out = say("1234 5678 9012")                                                              # full Aadhaar: refused
    assert out["step"] == "ask_detail"
    say("9 0 1 2")
    say("ಹೌದು")
    out = say("ಬೀಜ ಮತ್ತು ಗೊಬ್ಬರ ಖರೀದಿಸಲು")
    assert out["ended"] and out["status"] == "Completed", out
    rec = c.get(f"/api/calls/{cid}").json()
    blob = json.dumps(rec, ensure_ascii=False)
    assert "5566778899" not in blob and "5 5 6 6 7 7 8 8 9 9" not in blob and "1234 5678 9012" not in blob
    assert "8 9 9" in blob or "8899" in blob                                                # last 4 kept
    assert rec["status"] == "Completed"


@pytest.mark.parametrize("rule,said,ok", [
    ("digits", "my account is 1 2 3 4 5 6", "123456"),
    ("aadhaar_last4", "4 4 2 1", "4421"),
    ("aadhaar_last4", "1234 5678 9012", None),
    ("format", "s b i n 0 0 0 1 2 3 4", "SBIN0001234"),
])
def test_validation_rules(rule, said, ok):
    n = {"id": "d", "type": "call.ask_detail", "config": {"rule": rule, "format": "AAAA0999999", "length": 0}}
    run = workflows.Run.__new__(workflows.Run)
    assert run._detail(n, said) == ok


def test_the_demo_flow_is_offered_but_the_scenario_templates_are_unchanged():
    assert "loan_application" not in workflows.TEMPLATES
    assert "loan_application" in client().get("/api/workflows/blocks").json()["templates"]


def test_a_bad_format_is_refused_by_the_builder():
    g = workflows.DEMO_TEMPLATES["loan_application"]["graph"]
    bad = json.loads(json.dumps(g))
    node = next(n for n in bad["nodes"] if n["id"] == "acct")
    node["config"].update(rule="format", format="(a+)+$")
    assert any("format" in e for e in workflows.validate(bad))
