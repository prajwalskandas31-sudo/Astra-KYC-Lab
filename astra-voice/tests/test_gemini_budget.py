"""Gemini client on a small quota: cache, budget, cool-down and fallback. No network: a fake Gemini answers."""

import json
import time

import httpx

from server import llm

REPLY = {"intent": "side_reply", "reply": "ಸರಿ, ಖಂಡಿತ.", "reply_roman": "Sari, khanditha.",
         "reply_en": "Okay, sure.", "asks_to_continue": False, "mood": "calm"}


def ok(_req):
    return httpx.Response(200, json={"candidates": [{"finishReason": "STOP",
                                                     "content": {"parts": [{"text": json.dumps(REPLY)}]}}]})


def brain(handler, monkeypatch, rpm=14, rpd=480):
    monkeypatch.setattr(llm, "GEMINI_RPM", rpm)
    monkeypatch.setattr(llm, "GEMINI_RPD", rpd)
    b = llm.GeminiBrain("Astra Finance", "test-key")
    b.models = ["main", "spare"]
    b.budgets = {m: llm._Budget(rpm, rpd) for m in b.models}
    seen = []

    def record(req):
        seen.append(req.url.path.split("/")[-1].split(":")[0])
        return handler(req)

    b.http = httpx.Client(transport=httpx.MockTransport(record))
    return b, seen


def ctx(said, step="dob", lang="kn"):
    return {"lang": lang, "mode": "kyc", "step": step, "pending_question": "", "history": [], "said": said}


def test_same_remark_is_answered_from_cache(monkeypatch):
    b, seen = brain(ok, monkeypatch)
    assert b.converse(ctx("ನಾನು ತುಂಬಾ ಬ್ಯುಸಿ ಇದ್ದೀನಿ"))["reply"] == REPLY["reply"]
    assert b.converse(ctx("ನಾನು  ತುಂಬಾ ಬ್ಯುಸಿ ಇದ್ದೀನಿ!"))["reply"] == REPLY["reply"]  # spacing/punctuation differ
    assert len(seen) == 1 and b.usage()["cache_hits"] == 1


def test_cache_is_per_step_and_language(monkeypatch):
    b, seen = brain(ok, monkeypatch)
    b.converse(ctx("I am busy", step="dob", lang="en"))
    b.converse(ctx("I am busy", step="confirm_address", lang="en"))
    b.converse(ctx("I am busy", step="dob", lang="hi"))
    assert len(seen) == 3


def test_budget_moves_to_spare_model_then_offline(monkeypatch):
    b, seen = brain(ok, monkeypatch, rpm=2)
    for i in range(5):
        b.converse(ctx(f"remark number {'x' * i}"))
    assert seen == ["main", "main", "spare", "spare"]  # 5th turn: no budget anywhere -> offline answer
    assert b.usage()["skipped_no_budget"] == 1


def test_rate_limited_model_rests_and_spare_answers(monkeypatch):
    def handler(req):
        if "/main:" in req.url.path:
            return httpx.Response(429, json={"error": {"code": 429, "message": "Quota exceeded for metric: requests per minute",
                                                      "details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo",
                                                                   "retryDelay": "41s"}]}})
        return ok(req)
    b, seen = brain(handler, monkeypatch)
    assert b.converse(ctx("first remark")) is not None
    assert b.converse(ctx("second remark")) is not None
    assert seen == ["main", "spare", "spare"]  # main is not asked again while it rests
    assert 35 <= b.usage()["models"]["main"]["resting_s"] <= 41


def test_daily_quota_rests_until_reset(monkeypatch):
    def handler(_req):
        return httpx.Response(429, json={"error": {"message": "Quota exceeded: GenerateRequestsPerDayPerProjectPerModel"}})
    b, _ = brain(handler, monkeypatch)
    assert b.converse(ctx("anything at all")) is None
    assert b.usage()["models"]["main"]["resting_s"] > 120


def test_unsafe_reply_is_not_cached(monkeypatch):
    bad = dict(REPLY, reply="Your code is 4821")
    b, seen = brain(lambda _r: httpx.Response(200, json={"candidates": [{"finishReason": "STOP",
                    "content": {"parts": [{"text": json.dumps(bad)}]}}]}), monkeypatch)
    assert b.converse(ctx("tell me something")) is None
    assert b.converse(ctx("tell me something")) is None
    assert len(seen) == 2


def test_bad_key_pauses_all_models(monkeypatch):
    b, seen = brain(lambda _r: httpx.Response(403, json={"error": {"message": "bad key"}}), monkeypatch)
    assert b.converse(ctx("hello there")) is None
    assert b.converse(ctx("hello again")) is None
    assert len(seen) == 1


def test_overloaded_models_are_skipped_until_one_answers(monkeypatch):
    def handler(req):
        return ok(req) if "/third:" in req.url.path else httpx.Response(503, json={"error": {"message": "high demand"}})
    b, seen = brain(handler, monkeypatch)
    b.models.append("third")
    b.budgets["third"] = llm._Budget(14, 480)
    assert b.converse(ctx("first remark"))["reply"] == REPLY["reply"]
    assert seen == ["main", "spare", "third"]
    assert b.converse(ctx("second remark")) is not None
    assert seen[3:] == ["third"]   # the overloaded ones are resting


def test_all_overloaded_falls_back_to_offline_quickly(monkeypatch):
    b, seen = brain(lambda _r: httpx.Response(503, json={}), monkeypatch)
    t = time.monotonic()
    assert b.converse(ctx("anything")) is None
    assert seen == ["main", "spare"] and time.monotonic() - t < 1


def test_slow_model_is_raced_by_the_next_one(monkeypatch):
    monkeypatch.setattr(llm, "GEMINI_HEDGE", 0.1)

    def handler(req):
        if "/main:" in req.url.path:
            time.sleep(1.5)
        return ok(req)
    b, seen = brain(handler, monkeypatch)
    t = time.monotonic()
    assert b.converse(ctx("a slow one")) is not None
    assert seen == ["main", "spare"] and time.monotonic() - t < 1


def test_fast_model_is_not_raced(monkeypatch):
    b, seen = brain(ok, monkeypatch)
    b.converse(ctx("a fast one"))
    assert seen == ["main"]


def test_repeated_overload_rests_longer(monkeypatch):
    b, _ = brain(lambda _r: httpx.Response(503, json={}), monkeypatch)
    b._call("main", {}, 1)
    first = b.usage()["models"]["main"]["resting_s"]
    b._call("main", {}, 1)
    assert first == 30 and b.usage()["models"]["main"]["resting_s"] == 60
