"""Issue archive: every moment a call went wrong, kept apart from the call log and the audit trail, so staff can see
which flow steps and languages need better wording.

Logged per customer turn (main._process_turn) and when a call is cut mid-flow (main._hangup). Nothing here ever
changes a flow by itself: people read the archive and change the wording.

Each entry holds the call, organisation, language, step, what went wrong and a short snippet of what the customer
said, with Aadhaar, PAN, card and account numbers, OTPs and PINs masked (any run of 4+ digits is hidden)."""

from __future__ import annotations

import re

from . import brain, nlu

KINDS = {
    "low_confidence": "Speech heard with low confidence",
    "not_heard": "Nothing understood (speech-to-text gave no words)",
    "re_ask": "Question asked again (answer unclear twice or more)",
    "not_understood": "Customer said they don't understand",
    "handoff": "Handed to a person",
    "hangup_mid_flow": "Call cut before the flow finished",
    "llm_fallback": "Conversation model failed or was blocked; offline answer used",
}
SNIPPET_MAX = 160
_DIGITS = re.compile(r"\d[\d\s-]{2,}\d")


def mask(text: str, keep: int = 2, limit: int | None = SNIPPET_MAX) -> str:
    """What may be kept: the known ID formats masked by nlu.redact, then any run of 4+ digits hidden too (account
    numbers, OTPs, PINs, phone numbers), keeping at most the last `keep` digits so staff can tell answers apart."""
    safe, _ = nlu.redact(text or "")

    def hide(m: re.Match) -> str:
        digits = re.sub(r"\D", "", m.group(0))
        if len(digits) < 4 or (keep >= 4 and len(digits) <= keep):
            return m.group(0)
        return "•" * (len(digits) - keep) + digits[-keep:]
    out = _DIGITS.sub(hide, safe)
    return out[:limit] if limit else out


def snapshot(state: dict) -> dict:
    """The counters a turn is compared against."""
    return {"fails": state.get("fails", 0), "step": state.get("step"), "ended": bool(state.get("ended")),
            "fallbacks": state.get("model_fallbacks", 0), "blocks": len(state.get("guardrail_blocks") or [])}


def detect(before: dict, state: dict, text: str, confidence: float | None, silence: bool,
           low: float, secret_step: bool = False) -> list[tuple[str, str]]:
    """(kind, detail) for each thing that went wrong in this turn."""
    out = []
    said = (text or "").strip()
    if confidence is not None and 0 < confidence < low and said:
        out.append(("low_confidence", f"confidence {confidence:.2f}"))
    if state.get("step") == before["step"] and state.get("fails", 0) >= 2 and state.get("fails", 0) > before["fails"]:
        out.append(("re_ask", f"unclear {state['fails']} times in a row"))
    if said and not secret_step and brain.mood(said) == "confused":
        out.append(("not_understood", "customer said they did not understand"))
    if state.get("model_fallbacks", 0) > before["fallbacks"] or len(state.get("guardrail_blocks") or []) > before["blocks"]:
        out.append(("llm_fallback", "offline answer used instead of the model's"))
    if state.get("ended") and not before["ended"] and state.get("status") == "Needs human":
        out.append(("handoff", str(state.get("ended_reason") or "handed to staff")[:120]))
    return out
