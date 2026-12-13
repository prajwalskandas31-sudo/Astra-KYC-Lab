"""Workflow builder: blocks on a canvas, run as a phone/browser conversation.

A workflow is a small graph drawn in the Workflows page:

    {"nodes": [{"id": "n1", "type": "trigger.manual", "x": 40, "y": 80, "config": {}}, ...],
     "edges": [{"from": "n1", "port": "next", "to": "n2"}, ...]}

Three kinds of block sit on one canvas:

* triggers   start the workflow (staff click, CSV upload, missed call, inbound call, daily schedule)
* call steps are what Astra says and asks (consent, date of birth, confirm address, custom questions...)
* actions    do something (set status, ring back later, SMS, webhook to the CRM)

plus one event block, "When the call ends", whose actions run after the call with a
"completed" and a "not completed" branch.

The engine here is pure: it never touches the database or the network. Things to do
outside the conversation (webhooks, SMS, callbacks, customer status) are queued in
state["wf"]["effects"] and carried out by main.py after each turn.

Built-in lines come from prompts.py, so they are spoken in all 11 languages. Custom
lines are typed per language in the block; a language left blank falls back to English.
Only {name}, {first_name}, {business} and {answer.<key>} are filled in (no format strings).
"""

from __future__ import annotations

import hmac
import ipaddress
import re
from datetime import datetime, timezone
from typing import Callable
from urllib.parse import urlparse

from . import dialogue, nlu
from .prompts import LANGS, free, join, line

STATUSES = [dialogue.STATUS_COMPLETED, dialogue.STATUS_NEEDS_HUMAN, dialogue.STATUS_CALLBACK,
            dialogue.STATUS_REFUSED, dialogue.STATUS_NO_ANSWER]
CUSTOMER_STATUSES = ["Pending", *STATUSES]
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
MAX_NODES, MAX_EDGES, MAX_TEXT, MAX_WALK = 60, 120, 600, 80
FLOW_PREFIX = "flow:"

# ------------------------------------------------------------------ block catalog (also drives the canvas UI)
_MSG = {"key": "text", "label": "What Astra says", "kind": "message"}
_SAVE = {"key": "save_as", "label": "Save the answer as", "kind": "key", "placeholder": "e.g. pay_date"}

BLOCKS: dict[str, dict] = {
    # triggers
    "trigger.manual": {"group": "trigger", "label": "Start from the app", "icon": "▶",
                       "help": "Staff press Start call (browser or phone) on a customer.", "ports": ["next"], "config": []},
    "trigger.csv_upload": {"group": "trigger", "label": "Customers uploaded", "icon": "⇪",
                           "help": "Every customer in a new CSV upload is queued for a call (inside the calling hours).",
                           "ports": ["next"], "config": []},
    "trigger.missed_call": {"group": "trigger", "label": "Missed call received", "icon": "☎",
                            "help": "A known customer gives a missed call: Astra rings back with this workflow.",
                            "ports": ["next"], "config": []},
    "trigger.inbound": {"group": "trigger", "label": "Customer calls in", "icon": "📞",
                        "help": "A known customer dials the Astra number. Unknown callers still get form help.",
                        "ports": ["next"], "config": []},
    "trigger.schedule": {"group": "trigger", "label": "Every day at a time", "icon": "⏰",
                         "help": "Once a day, queue a call for each customer whose status matches.",
                         "ports": ["next"], "config": [
                             {"key": "time", "label": "Time (IST)", "kind": "time", "default": "10:00"},
                             {"key": "days", "label": "Days", "kind": "days", "default": DAYS[:6]},
                             {"key": "status", "label": "Customers with status", "kind": "select",
                              "options": CUSTOMER_STATUSES, "default": "Pending"}]},
    # call steps
    "call.greet": {"group": "call", "label": "Greeting + notices", "icon": "👋",
                   "help": "Hello, who is calling, the safety notice and the privacy notice (all languages).",
                   "ports": ["next"], "config": []},
    "call.consent": {"group": "call", "label": "Ask consent", "icon": "✔", "interactive": True,
                     "help": "Asks to continue a recorded call. 'No' takes the no branch.",
                     "ports": ["yes", "no"], "config": []},
    "call.say": {"group": "call", "label": "Say something", "icon": "💬",
                 "help": "Astra says your text, then carries on.", "ports": ["next"], "config": [_MSG]},
    "call.ask_yes_no": {"group": "call", "label": "Yes / no question", "icon": "❓", "interactive": True,
                        "help": "Your question; the answer picks the branch.", "ports": ["yes", "no"],
                        "config": [_MSG, _SAVE]},
    "call.ask_text": {"group": "call", "label": "Ask a question", "icon": "✎", "interactive": True,
                      "help": "Your question; the answer is saved on the call record (Aadhaar and card numbers are masked).",
                      "ports": ["next"], "config": [_MSG, _SAVE]},
    "call.ask_detail": {"group": "call", "label": "Ask and check a detail", "icon": "🔢", "interactive": True,
                        "help": "Asks for a detail (account number, last 4 of Aadhaar, IFSC...), checks it against a "
                                "rule, and can read it back for the customer to confirm or correct. Saved masked: only "
                                "the last 4 characters are kept.",
                        "ports": ["next"], "config": [
                            _MSG, _SAVE,
                            {"key": "rule", "label": "Check", "kind": "select", "default": "digits",
                             "options": ["digits", "aadhaar_last4", "format", "text"]},
                            {"key": "length", "label": "Exact number of digits (0 = any)", "kind": "number", "default": 0,
                             "min": 0, "max": 30, "unit": " digits"},
                            {"key": "format", "label": "Format (A = letter, 9 = digit, * = either), e.g. AAAA0999999",
                             "kind": "format", "placeholder": "AAAA0******"},
                            {"key": "readback", "label": "Read it back to confirm", "kind": "select", "default": "yes",
                             "options": ["yes", "no"]}]},
    "call.verify_dob": {"group": "call", "label": "Check date of birth", "icon": "🎂", "interactive": True,
                        "help": "Compares the spoken date of birth with the record.", "ports": ["match", "mismatch"], "config": []},
    "call.verify_pan": {"group": "call", "label": "Check PAN last 4", "icon": "🪪", "interactive": True,
                        "help": "Compares the last four PAN digits with the record.", "ports": ["match", "mismatch"], "config": []},
    "call.verify_astra_id": {"group": "call", "label": "Check Astra ID", "icon": "🏦", "interactive": True,
                             "help": "Asks for the 4-digit Astra ID the branch gave the customer in person (never by SMS) "
                                     "and compares it with the record. No ID on record: takes the mismatch path at once.",
                             "ports": ["match", "mismatch"], "config": []},
    "call.send_code": {"group": "call", "label": "SMS call code", "icon": "🔐", "interactive": True,
                       "help": "Sends a 4-digit code by SMS and asks the customer to read it back.",
                       "ports": ["verified", "failed"], "config": []},
    "call.confirm_field": {"group": "call", "label": "Confirm a detail", "icon": "📋", "interactive": True,
                           "help": "Reads the name or address on record. A correction goes to the review queue.",
                           "ports": ["confirmed", "corrected"], "config": [
                               {"key": "field", "label": "Detail", "kind": "select", "options": ["name", "address"],
                                "default": "address"}]},
    "call.kyc_standard": {"group": "call", "label": "Full KYC script", "icon": "🛡",
                          "help": "Hands the rest of the call to the complete, tested KYC conversation.",
                          "ports": [], "config": []},
    "call.form_help": {"group": "call", "label": "Form-filling help", "icon": "📝",
                       "help": "Hands the rest of the call to the paper-form helper.", "ports": [], "config": []},
    "call.handoff": {"group": "call", "label": "Hand to a person", "icon": "🙋",
                     "help": "Ends the call; a staff member will call back (Needs human).", "ports": [], "config": []},
    "call.end": {"group": "call", "label": "End the call", "icon": "⏹", "ports": [], "help": "Says goodbye and ends the call.",
                 "config": [{"key": "status", "label": "Result", "kind": "select", "options": STATUSES,
                             "default": dialogue.STATUS_COMPLETED},
                            {**_MSG, "label": "Goodbye line (optional)"}]},
    # actions
    "action.set_status": {"group": "action", "label": "Set customer status", "icon": "🏷", "ports": ["next"],
                          "help": "Changes the status shown in the customer list.",
                          "config": [{"key": "status", "label": "Status", "kind": "select", "options": CUSTOMER_STATUSES,
                                      "default": dialogue.STATUS_COMPLETED}]},
    "action.schedule_callback": {"group": "action", "label": "Call again later", "icon": "🔁", "ports": ["next"],
                                 "help": "Queues another call with this workflow (inside calling hours).",
                                 "config": [{"key": "minutes", "label": "After (minutes)", "kind": "number", "default": 120,
                                             "min": 1, "max": 10080}]},
    "action.send_sms": {"group": "action", "label": "Send an SMS", "icon": "✉", "ports": ["next"],
                        "help": "Sends your text to the customer's phone. Never put codes or ID numbers here.",
                        "config": [{"key": "text", "label": "SMS text", "kind": "textarea", "max": 300}]},
    "action.webhook": {"group": "action", "label": "Notify your CRM", "icon": "🔗", "ports": ["next"],
                       "help": "POSTs a call summary (no transcript) as JSON to an https address.",
                       "config": [{"key": "url", "label": "https:// address", "kind": "url"}]},
    # event
    "event.call_ended": {"group": "event", "label": "When the call ends", "icon": "⚑",
                         "help": "Actions after the call. Not completed = no answer, refused, callback or needs human.",
                         "ports": ["completed", "not_completed"], "config": []},
}
TRIGGERS = [k for k, v in BLOCKS.items() if v["group"] == "trigger"]
HANDOVER = {"call.kyc_standard": "kyc", "call.form_help": "form"}
STEP_OF = {"call.consent": "consent", "call.verify_dob": "dob", "call.verify_pan": "pan", "call.send_code": "otp",
           "call.verify_astra_id": "astra_id",
           "call.ask_detail": "ask_detail",
           "call.ask_yes_no": "ask_yes_no", "call.ask_text": "ask_text"}
YES_NO = {"call.consent", "call.ask_yes_no", "call.confirm_field"}
DETAIL_FORMAT = re.compile(r"[A-Za-z0-9*/ -]{1,30}")


class WorkflowError(ValueError):
    pass


# ------------------------------------------------------------------ validation
def _text_of(cfg_text) -> dict:
    if isinstance(cfg_text, str):
        return {"en": cfg_text}
    return cfg_text if isinstance(cfg_text, dict) else {}


def blocked_host(host: str) -> bool:
    """True for addresses a webhook must never reach (this server, the LAN, cloud metadata)."""
    host = (host or "").strip("[]").lower()
    if not host or host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return not ip.is_global


def check_url(url: str) -> str | None:
    p = urlparse(url or "")
    if p.scheme != "https" or not p.hostname:
        return "must be an https:// address"
    if blocked_host(p.hostname) or p.username or p.password:
        return "must be a public https address"
    return None


STRUCTURAL = ("The workflow is empty.", "Too many blocks", "A block has a bad id.", "Unknown block type",
              "Two blocks share the id", "A block has a bad position", "A link points at", "has no '")


def structural_error(graph) -> str | None:
    """A graph that is malformed (not just unfinished): never stored, even as a draft."""
    if not isinstance(graph, dict):
        return "The workflow is empty."
    errs = validate(graph)
    return errs[0] if errs and any(m in errs[0] for m in STRUCTURAL) else None


def validate(graph: dict) -> list[str]:
    """Problems that stop a workflow from being switched on. Empty list = good to go."""
    errs: list[str] = []
    nodes, edges = graph.get("nodes"), graph.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list):
        return ["The workflow is empty."]
    if len(nodes) > MAX_NODES or len(edges) > MAX_EDGES:
        return [f"Too many blocks (max {MAX_NODES}) or links (max {MAX_EDGES})."]
    by_id = {}
    for n in nodes:
        if not isinstance(n, dict) or not isinstance(n.get("id"), str) or not re.fullmatch(r"[\w-]{1,40}", n["id"]):
            return ["A block has a bad id."]
        if n.get("type") not in BLOCKS:
            return [f"Unknown block type {str(n.get('type'))[:40]!r}."]
        if n["id"] in by_id:
            return [f"Two blocks share the id {n['id']}."]
        if not all(isinstance(n.get(k), (int, float)) and not isinstance(n.get(k), bool)
                   and -10000 <= n[k] <= 20000 for k in ("x", "y")):
            return ["A block has a bad position on the canvas."]
        by_id[n["id"]] = n
    out: dict[tuple, str] = {}
    for e in edges:
        if not isinstance(e, dict) or e.get("from") not in by_id or e.get("to") not in by_id:
            return ["A link points at a block that does not exist."]
        src = by_id[e["from"]]
        if e.get("port") not in BLOCKS[src["type"]]["ports"]:
            return [f"'{BLOCKS[src['type']]['label']}' has no '{e.get('port')}' exit."]
        if (e["from"], e["port"]) in out:
            errs.append(f"'{BLOCKS[src['type']]['label']}' has two links from its '{e['port']}' exit.")
        if BLOCKS[by_id[e["to"]]["type"]]["group"] in ("trigger", "event"):
            errs.append("Nothing can link into a trigger or 'When the call ends'.")
        out[(e["from"], e["port"])] = e["to"]

    triggers = [n for n in nodes if BLOCKS[n["type"]]["group"] == "trigger"]
    if not triggers:
        errs.append("Add a trigger: how does this workflow start?")
    starts = {out.get((t["id"], "next")) for t in triggers}
    if any(out.get((t["id"], "next")) is None for t in triggers):
        errs.append("Link every trigger to the first call step.")
    if len(starts - {None}) > 1:
        errs.append("All triggers must lead to the same first step.")
    events = [n for n in nodes if n["type"] == "event.call_ended"]
    if len(events) > 1:
        errs.append("Use only one 'When the call ends' block.")

    def reach(start_ids) -> set[str]:
        seen, todo = set(), [s for s in start_ids if s]
        while todo:
            i = todo.pop()
            if i in seen:
                continue
            seen.add(i)
            todo += [out[(i, p)] for p in BLOCKS[by_id[i]["type"]]["ports"] if (i, p) in out]
        return seen

    call_part = reach(starts - {None})
    after = reach(out.get((ev["id"], p)) for ev in events for p in ("completed", "not_completed"))
    if any(BLOCKS[by_id[i]["type"]]["group"] != "action" for i in after):
        errs.append("After the call ends only actions can run (no call steps).")
    if starts - {None} and not any(BLOCKS[by_id[i]["type"]]["group"] == "call" for i in call_part):
        errs.append("The call has no steps: add at least one call block after the trigger.")
    # cycles would let a call loop forever
    state: dict[str, int] = {}

    def cyclic(i: str) -> bool:
        state[i] = 1
        for p in BLOCKS[by_id[i]["type"]]["ports"]:
            j = out.get((i, p))
            if j and (state.get(j) == 1 or (state.get(j) is None and cyclic(j))):
                return True
        state[i] = 2
        return False

    if any(state.get(i) is None and cyclic(i) for i in by_id):
        errs.append("The links go round in a loop. Every path must end.")

    for n in nodes:
        spec, cfg, label = BLOCKS[n["type"]], n.get("config") or {}, BLOCKS[n["type"]]["label"]
        if not isinstance(cfg, dict):
            errs.append(f"'{label}' has bad settings.")
            continue
        for f in spec["config"]:
            v = cfg.get(f["key"])
            if f["kind"] == "message":
                texts = _text_of(v)
                if any(not isinstance(t, str) or len(t) > MAX_TEXT for t in texts.values()) or any(k not in LANGS for k in texts):
                    errs.append(f"'{label}': text is too long or in an unknown language.")
                elif n["type"] != "call.end" and not any(t.strip() for t in texts.values()):
                    errs.append(f"'{label}': type what Astra should say.")
            elif f["kind"] == "key" and v and not re.fullmatch(r"[a-z][a-z0-9_]{0,30}", str(v)):
                errs.append(f"'{label}': save name must be lowercase letters, digits or _.")
            elif f["kind"] == "select" and v is not None and v not in f["options"]:
                errs.append(f"'{label}': pick one of {', '.join(f['options'])}.")
            elif f["kind"] == "url" and (e := check_url(str(v or ""))):
                errs.append(f"'{label}': the address {e}.")
            elif f["kind"] == "textarea" and (not str(v or "").strip() or len(str(v)) > f.get("max", MAX_TEXT)):
                errs.append(f"'{label}': text is empty or longer than {f.get('max', MAX_TEXT)} characters.")
            elif f["kind"] == "number" and v is not None:
                try:
                    ok = f["min"] <= int(v) <= f["max"]
                except (TypeError, ValueError):
                    ok = False
                if not ok:
                    errs.append(f"'{label}': {f['label'].lower()} must be {f['min']}-{f['max']}.")
            elif f["kind"] == "format" and (n.get("config") or {}).get("rule") == "format" and (
                    not v or not DETAIL_FORMAT.fullmatch(str(v))):
                errs.append(f"'{label}': the format may use A (letter), 9 (digit), * (either), and - / or spaces, "
                            "up to 30 characters.")
            elif f["kind"] == "time" and v is not None and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(v)):
                errs.append(f"'{label}': time must look like 10:30.")
            elif f["kind"] == "days" and v is not None and (not isinstance(v, list) or not v or set(v) - set(DAYS)):
                errs.append(f"'{label}': pick at least one day.")
    return list(dict.fromkeys(errs))


def triggers_of(graph: dict) -> list[dict]:
    return [n for n in graph.get("nodes", []) if n.get("type") in TRIGGERS]


def cfg(node: dict, key: str):
    v = (node.get("config") or {}).get(key)
    if v is None:
        v = next((f.get("default") for f in BLOCKS[node["type"]]["config"] if f["key"] == key), None)
    return v


# ------------------------------------------------------------------ conversation
_VAR = re.compile(r"\{(name|first_name|business|answer\.[a-z][a-z0-9_]{0,30})\}")


class Run:
    """One turn of a workflow call. Wraps the state dict (state["wf"] holds the graph snapshot)."""

    def __init__(self, state: dict, customer: dict, business, otp_sender: Callable[[dict], bool] | None = None):
        self.s = state
        self.w = state["wf"]
        self.c = customer
        self.cfg = dialogue._cfg(business)
        self.otp_sender = otp_sender
        g = self.w["graph"]
        self.nodes = {n["id"]: n for n in g["nodes"]}
        self.out = {(e["from"], e["port"]): e["to"] for e in g["edges"]}

    # -------------------------------------------------------------- speech helpers
    def verified(self) -> bool:
        """Caller ID can be spoofed: on calls the customer made to us, record details wait for a passed check."""
        if not self.w.get("inbound"):
            return True
        return str(self.s.get("verification", "")).startswith("Passed") or self.s["otp"].get("status") == "matched"

    def L(self, key: str, **kw) -> dict:
        return line(key, self.s["lang"], name=self.c.get("name", "") if self.verified() else "", business=self.cfg["name"],
                    retention=self.cfg["retention"], grievance=self.cfg["grievance"], **kw)

    def custom(self, value) -> dict | None:
        texts = {k: v for k, v in _text_of(value).items() if isinstance(v, str) and v.strip()}
        if not texts:
            return None
        lang = self.s["lang"]
        native = texts.get(lang) or texts.get("en") or next(iter(texts.values()))
        english = texts.get("en") or native
        return free(self._fill(native), self._fill(native), self._fill(english))

    def _fill(self, text: str) -> str:
        name = (self.c.get("name") or "") if self.verified() else ""
        vals = {"name": name, "first_name": name.split(" ")[0] if name else "", "business": self.cfg["name"]}

        def sub(m: re.Match) -> str:
            k = m.group(1)
            if k.startswith("answer.") and self.verified():
                return str(self.w["vars"].get(k[7:], ""))
            return vals.get(k, "")
        return _VAR.sub(sub, text)

    def next_of(self, node_id: str, port: str) -> str | None:
        return self.out.get((node_id, port))

    # -------------------------------------------------------------- walking the graph
    def start(self) -> dict:
        first = next((self.next_of(t["id"], "next") for t in triggers_of(self.w["graph"])), None)
        return self.walk(first, [])

    def walk(self, node_id: str | None, parts: list[dict]) -> dict:
        for _ in range(MAX_WALK):
            if node_id is None:   # ran off the end of the drawing: a polite goodbye
                return self.end(dialogue.STATUS_COMPLETED, parts + [self.L("thanks")], "Workflow finished")
            n = self.nodes[node_id]
            t = n["type"]
            self.w["path"].append(node_id)
            if t == "call.greet":
                offer = [self.L("lang_offer")] if self.w.get("lang_auto") else []
                parts += [self.L("greeting"), *offer, self.L("safety_notice"), self.L("privacy_notice")]
                node_id = self.next_of(node_id, "next")
            elif t == "call.say":
                parts += [u for u in [self.custom(cfg(n, "text"))] if u]
                node_id = self.next_of(node_id, "next")
            elif BLOCKS[t]["group"] == "action":
                self.act(n)
                node_id = self.next_of(node_id, "next")
            elif t == "call.end":
                status = cfg(n, "status")
                bye = self.custom(cfg(n, "text")) or self._goodbye(status)
                return self.end(status, parts + [bye], "Workflow reached 'End the call'")
            elif t == "call.handoff":
                return self.end(dialogue.STATUS_NEEDS_HUMAN, parts + [self.L("handoff")], "Workflow handed the call to staff")
            elif t == "call.confirm_field" and not self.verified():
                return self.end(dialogue.STATUS_NEEDS_HUMAN, parts + [self.L("handoff")],
                                "Inbound call reached 'Confirm a detail' before identity was verified")
            elif t in HANDOVER:
                self.w["handover"] = HANDOVER[t]
                self.w["handover_intro"] = parts
                return join(*parts) if parts else free("")
            elif t == "call.send_code" and not (self.otp_sender and self.cfg["otp"] and self.otp_sender(self.s)):
                if self.s.pop("otp_limited", False):   # fail closed: the 'failed' path must not become a way round the code
                    self.s["otp"] = {"status": "limit reached", "tries": 0}
                    return self.end(dialogue.STATUS_NEEDS_HUMAN, parts + [self.L("handoff")], "SMS code limit reached for this person")
                self.s["otp"] = {"status": "unavailable", "tries": 0}
                parts.append(self.L("otp_unavailable"))
                node_id = self.next_of(node_id, "failed")
            elif t == "call.verify_astra_id" and len(nlu.digit_string(self.c.get("astra_id") or "")) != 4:
                # never ask for an ID the bank has not issued to this customer
                self.s["astra_id_check"] = {"why": "workflow", "tries": 0, "status": "not on record"}
                node_id = self.next_of(node_id, "mismatch")
            elif BLOCKS[t].get("interactive"):
                if t == "call.verify_astra_id":
                    self.s["astra_id_check"] = {"why": "workflow", "tries": 0, "status": "asked"}
                if t == "call.send_code":
                    self.s["otp"] = {"status": "sent", "tries": 0}
                self.w.update(node=node_id, awaiting=None, fails=0)
                self.s["step"] = self.step_name(n)
                if t == "call.confirm_field":
                    self.s["fields"][cfg(n, "field")] = "pending"
                return join(*parts, self.ask(n))
            else:   # triggers and events are never walked into (validation)
                node_id = self.next_of(node_id, "next")
        return self.end(dialogue.STATUS_NEEDS_HUMAN, parts + [self.L("handoff")], "Workflow too long")

    def step_name(self, n: dict) -> str:
        if n["type"] == "call.confirm_field":
            return f"{'capture' if self.w.get('awaiting') == 'capture' else 'confirm'}_{cfg(n, 'field')}"
        return STEP_OF.get(n["type"], n["type"].split(".")[-1])

    def ask(self, n: dict) -> dict:
        t = n["type"]
        if t == "call.consent":
            return self.L("consent_ask")
        if t in ("call.ask_yes_no", "call.ask_text"):
            return self.custom(cfg(n, "text")) or self.L("thanks")
        if t == "call.verify_dob":
            return self.L("dob_ask")
        if t == "call.verify_pan":
            return self.L("pan_ask")
        if t == "call.ask_detail" and self.w.get("awaiting") == "confirm":
            return self.L("correction_repeat", value=self._spoken(n, self.w.get("pending", "")))
        if t == "call.ask_detail":
            return self.custom(cfg(n, "text")) or self.L("thanks")
        if t == "call.verify_astra_id":
            return self.L("astra_id_ask") if self.s.get("astra_id_check", {}).get("tries", 0) == 0 \
                else self.L("astra_id_rephrase")
        if t == "call.send_code":
            return self.L("otp_ask") if self.s["otp"].get("tries", 0) == 0 else self.L("otp_rephrase")
        if t == "call.confirm_field":
            f = cfg(n, "field")
            if self.w.get("awaiting") == "capture":
                return self.L(f"ask_correct_{f}")
            return self.L(f"confirm_{f}", value=self.c.get(f, ""))
        return self.L("thanks")

    def _goodbye(self, status: str) -> dict:
        if status == dialogue.STATUS_COMPLETED:
            key = "closing_corrections" if self.s["corrections"] else "closing_ok"
            return self.L(key)
        return self.L({dialogue.STATUS_CALLBACK: "callback_ok", dialogue.STATUS_REFUSED: "refused",
                       dialogue.STATUS_NO_ANSWER: "no_answer_end"}.get(status, "handoff"))

    def end(self, status: str, parts: list[dict], reason: str) -> dict:
        self.s.update(ended=True, status=status, step="ended", ended_reason=reason)
        self.w["node"] = None
        self.w.pop("pending", None)   # a detail awaiting read-back is never kept once the call is over
        return join(*parts)

    def act(self, n: dict) -> None:
        t = n["type"]
        if t == "action.set_status":
            self.w["customer_status"] = cfg(n, "status")   # wins over the call result when the call ends
            self.w["effects"].append({"do": "set_status", "status": cfg(n, "status")})
        elif t == "action.schedule_callback":
            self.w["effects"].append({"do": "callback", "minutes": int(cfg(n, "minutes") or 120)})
        elif t == "action.send_sms":
            self.w["effects"].append({"do": "sms", "text": self._fill(str(cfg(n, "text") or ""))[:300]})
        elif t == "action.webhook":
            self.w["effects"].append({"do": "webhook", "url": cfg(n, "url")})

    # -------------------------------------------------------------- one customer turn
    def handle(self, text: str, confidence: float | None, silence: bool) -> tuple[dict, str]:
        n = self.nodes.get(self.w.get("node") or "")
        if n is None:
            return self.end(dialogue.STATUS_NEEDS_HUMAN, [self.L("handoff")], "Workflow lost its place"), "Workflow error"
        text = (text or "").strip()[:dialogue.MAX_TEXT]
        if silence or not text:
            self.s["silences"] = self.s.get("silences", 0) + 1
            if self.s["silences"] >= dialogue.MAX_SILENCES:
                return self.end(dialogue.STATUS_NO_ANSWER, [self.L("no_answer_end")], "No reply"), "Silence (final)"
            return join(self.L("still_there"), self.ask(n)), "Silence"
        self.s["silences"] = 0
        if nlu.wants_stop(text):
            return self.end(dialogue.STATUS_REFUSED, [self.L("stopped")], "Customer asked to stop"), "Asked to stop"
        if nlu.wants_human(text):
            return self.end(dialogue.STATUS_NEEDS_HUMAN, [self.L("handoff")], "Customer asked for a person"), "Asked for a person"
        if nlu.wants_callback(text):
            self.s["callback"] = True
            return self.end(dialogue.STATUS_CALLBACK, [self.L("callback_ok")], "Customer asked to be called later"), "Call me later"
        lang = nlu.requested_lang(text)
        if lang and lang in LANGS and lang != self.s["lang"]:
            self.s["lang"] = lang
            return join(self.L("lang_switched"), self.ask(n)), f"Language switched to {lang}"
        if nlu.wants_repeat(text):
            return self.ask(n), "Asked to repeat"
        if confidence is not None and 0 < confidence < dialogue.LOW_CONFIDENCE and (
                n["type"] == "call.consent" or not self._plain_answer(n, text)):
            return self.unclear(n), "Low recognition confidence"
        handler = getattr(self, "on_" + n["type"].split(".")[1])
        result = handler(n, text)
        if result is None:
            return self.unclear(n), "Unclear"
        return result

    def _plain_answer(self, n: dict, text: str) -> bool:
        """Does a low-confidence transcript still clearly answer this block (see dialogue's rule)?"""
        t = n["type"]
        if t in YES_NO and self.w.get("awaiting") != "capture":
            return nlu.yes_no(text) is not None
        if t == "call.verify_dob":
            return nlu.check_dob(text, self.c.get("date_of_birth", ""))[0] != "unclear"
        if t == "call.verify_pan":
            return nlu.check_pan_last4(text, self.c.get("pan_last4", ""))[0] != "unclear"
        if t in ("call.send_code", "call.verify_astra_id"):
            return len(nlu.digit_string(text)) == 4
        if t == "call.ask_detail":
            if self.w.get("awaiting") == "confirm":
                return nlu.yes_no(text) is not None
            return cfg(n, "rule") != "text" and self._detail(n, text) is not None
        return False

    def unclear(self, n: dict) -> dict:
        self.w["fails"] = self.w.get("fails", 0) + 1
        if self.w["fails"] >= dialogue.MAX_FAILS:
            return self.end(dialogue.STATUS_NEEDS_HUMAN, [self.L("too_many")], "Could not understand the answers")
        hint = [self.L("yesno_only")] if n["type"] in YES_NO and self.w.get("awaiting") != "capture" else []
        return join(self.L("unclear"), self.ask(n), *hint)

    def go(self, n: dict, port: str, parts: list[dict], note: str) -> tuple[dict, str]:
        self.w["awaiting"] = None
        return self.walk(self.next_of(n["id"], port), parts), note

    def _save(self, n: dict, value: str) -> None:
        key = cfg(n, "save_as")
        if key:
            self.w["vars"][key] = nlu.redact(value)[0][:200]

    # -------------------------------------------------------------- block handlers (None = unclear)
    def on_consent(self, n, text):
        yn = nlu.yes_no(text)
        if yn == "yes":
            self.s["consent_at"] = dialogue._now()
            return self.go(n, "yes", [], "Consent given")
        if yn == "no":
            return self.go(n, "no", [], "Consent refused")
        return None

    def on_ask_yes_no(self, n, text):
        yn = nlu.yes_no(text)
        if yn is None:
            return None
        self._save(n, yn)
        return self.go(n, yn, [], f"Answered {yn}")

    def on_ask_text(self, n, text):
        clean, _ = nlu.redact(text)
        if len(clean.strip()) < 1:
            return None
        self._save(n, clean.strip())
        return self.go(n, "next", [self.L("thanks")], f"Answer saved: {clean.strip()[:80]}")

    def on_verify_dob(self, n, text):
        result, heard = nlu.check_dob(text, self.c.get("date_of_birth", ""))
        if result == "unclear" or heard is None:
            return None
        self.s["dob_heard"] = heard["en"] if isinstance(heard, dict) else heard
        said = self.L("heard", value=heard)
        if result == "match":
            self.s["verification"] = "Passed (date of birth)"
            return self.go(n, "match", [said, self.L("match")], f"DOB heard {self.s['dob_heard']}: match")
        self.s["verification"] = "Failed (date of birth mismatch)"
        return self.go(n, "mismatch", [said, self.L("no_match")], f"DOB heard {self.s['dob_heard']}: mismatch")

    def on_verify_pan(self, n, text):
        result, heard = nlu.check_pan_last4(text, self.c.get("pan_last4", ""))
        if result == "unclear" or heard is None:
            return None
        self.s["pan_heard"] = heard
        said = self.L("heard", value=heard)
        if result == "match":
            self.s["verification"] = "Passed (PAN last 4)"
            return self.go(n, "match", [said, self.L("match")], f"PAN heard {heard}: match")
        self.s["verification"] = "Failed (PAN mismatch)"
        return self.go(n, "mismatch", [said, self.L("no_match")], f"PAN heard {heard}: mismatch")

    def on_verify_astra_id(self, n, text):
        """Branch-issued Astra ID: compared in constant time, never stored, never read back."""
        check = self.s.setdefault("astra_id_check", {"why": "workflow", "tries": 0, "status": "asked"})
        digits = nlu.digit_string(text)
        if len(digits) != 4:
            if not digits and (nlu.yes_no(text) == "no" or dialogue._NO_ASTRA_ID.search(text)):
                check["status"] = "not given"
                return self.go(n, "mismatch", [self.L("astra_id_none")], "Customer has no Astra ID at hand")
            return None
        record = nlu.digit_string(self.c.get("astra_id") or "")
        if hmac.compare_digest(digits.encode(), record.encode()):
            check["status"] = "matched"
            v = str(self.s.get("verification") or "")
            self.s["verification"] = f"{v} + Astra ID" if v.startswith("Passed") else "Passed (Astra ID)"
            return self.go(n, "match", [self.L("astra_id_ok")], "Astra ID matched")
        check["tries"] = check.get("tries", 0) + 1
        if check["tries"] >= dialogue.ASTRA_ID_MAX_TRIES:
            check["status"] = "failed"
            self.s["verification"] = "Failed (Astra ID mismatch)"
            return self.go(n, "mismatch", [self.L("no_match")], "Astra ID mismatch (final)")
        return join(self.L("astra_id_wrong")), "Astra ID mismatch"

    # ------------------------------------------------------------------ ask and check a detail
    def _detail(self, n: dict, text: str) -> str | None:
        """The value the rule accepts from what was said, or None (asked again)."""
        rule = cfg(n, "rule")
        if rule == "text":
            clean = nlu.redact(text)[0].strip()
            return clean[:200] or None
        if rule == "format":
            mask = str(cfg(n, "format") or "")
            rx = "".join("[A-Z]" if c in "Aa" else r"\d" if c == "9" else "[A-Z0-9]" if c == "*" else re.escape(c.upper())
                         for c in mask.replace(" ", ""))
            said = re.sub(r"[\s.]", "", text).upper()
            m = re.search(rx, said) if rx else None
            return m.group(0) if m else None
        digits = nlu.digit_string(text)
        if rule == "aadhaar_last4":
            return digits if len(digits) == 4 else None   # never the whole Aadhaar number
        want = int(cfg(n, "length") or 0)
        return digits if digits and (not want or len(digits) == want) else None

    def _spoken(self, n: dict, value: str) -> str:
        return value if cfg(n, "rule") == "text" else " ".join(value)

    def _keep(self, n: dict, value: str) -> str:
        """What is saved: numbers and codes masked to their last 4 characters (the read-back already confirmed them)."""
        if cfg(n, "rule") in ("text", "aadhaar_last4") or len(value) <= 4:
            return value[:200]
        return "•" * (len(value) - 4) + value[-4:]

    def on_ask_detail(self, n, text):
        w = self.w
        if w.get("awaiting") == "confirm":
            yn = nlu.yes_no(text)
            fresh = self._detail(n, text) if yn != "yes" else None
            if yn == "yes":
                value = w.pop("pending", "")
                key = cfg(n, "save_as")
                if key:
                    w["vars"][key] = self._keep(n, value)
                return self.go(n, "next", [self.L("thanks")], "Detail confirmed after read-back")
            if fresh:   # "no, it is 4 4 5 ..." : the correction itself, read back again
                w["pending"] = fresh
                w["corrections"] = w.get("corrections", 0) + 1
                return self.L("correction_repeat", value=self._spoken(n, fresh)), "Customer corrected the detail; read back again"
            if yn == "no":
                w.update(awaiting=None, fails=0)
                w.pop("pending", None)
                w["corrections"] = w.get("corrections", 0) + 1
                return self.custom(cfg(n, "text")) or self.L("thanks"), "Read-back was wrong; asked again"
            return None
        value = self._detail(n, text)
        if value is None:
            if cfg(n, "rule") == "aadhaar_last4" and len(nlu.digit_string(text)) > 4:
                return join(self.L("unclear"), self.custom(cfg(n, "text")) or self.L("thanks")), \
                    "More than the last 4 Aadhaar digits were said; not kept, asked again"
            return None
        if cfg(n, "readback") == "yes":
            w.update(awaiting="confirm", pending=value)
            return self.L("correction_repeat", value=self._spoken(n, value)), "Detail heard; read back to confirm"
        key = cfg(n, "save_as")
        if key:
            w["vars"][key] = self._keep(n, value)
        return self.go(n, "next", [self.L("thanks")], "Detail saved")

    def on_send_code(self, n, text):
        digits = nlu.digit_string(text)
        if len(digits) != 4:
            return None
        otp = self.s["otp"]
        expired = datetime.fromisoformat(self.s.get("otp_expires", "1970-01-01T00:00:00+00:00")) < datetime.now(timezone.utc)
        good = (not expired and self.s.get("otp_hash")
                and hmac.compare_digest(dialogue.otp_hash(self.s.get("otp_salt", ""), digits), self.s["otp_hash"]))
        if good:
            otp["status"] = "matched"
            self.s.pop("otp_hash", None)
            return self.go(n, "verified", [self.L("otp_ok")], "SMS call code matched")
        otp["tries"] = otp.get("tries", 0) + 1
        if otp["tries"] >= dialogue.OTP_MAX_TRIES:
            otp["status"] = "failed"
            self.s.pop("otp_hash", None)
            return self.go(n, "failed", [self.L("otp_wrong")], "SMS call code mismatch (final)")
        return join(self.L("otp_wrong"), self.L("otp_rephrase")), "SMS call code mismatch"

    def on_confirm_field(self, n, text):
        field = cfg(n, "field")
        if self.w.get("awaiting") == "capture":
            content = nlu.correction_content(text)
            if len(content) < 2:
                return None
            return self._correct(n, field, content)
        yn = nlu.yes_no(text)
        if yn is None and nlu.same_as_record(text, self.c.get(field, "")):
            yn = "yes"
        if yn == "yes":
            self.s["fields"][field] = "confirmed"
            return self.go(n, "confirmed", [], f"{field.title()} confirmed")
        if yn == "no":
            content = nlu.correction_content(text)
            if len(content) >= 3:
                return self._correct(n, field, content)
            self.w["awaiting"] = "capture"
            self.w["fails"] = 0
            self.s["step"] = self.step_name(n)
            return self.ask(n), f"{field.title()} marked wrong"
        return None

    def _correct(self, n: dict, field: str, value: str) -> tuple[dict, str]:
        value, red = nlu.redact(value)
        if red:
            self.s.setdefault("redactions", []).extend(red)
        self.s["fields"][field] = "corrected"
        self.s["corrections"].append({"field": field, "old": self.c.get(field, ""), "new": value,
                                      "at": dialogue._now(), "status": "Flagged for staff review"})
        return self.go(n, "corrected", [self.L("correction_saved")], f"{field.title()} correction noted: {value}")

    # -------------------------------------------------------------- after the call
    def after_call(self) -> None:
        """Queue the actions on the 'When the call ends' branch that matches the result."""
        ev = next((n for n in self.w["graph"]["nodes"] if n["type"] == "event.call_ended"), None)
        if ev is None or self.w.get("after_done"):
            return
        self.w["after_done"] = True
        port = "completed" if self.s.get("status") == dialogue.STATUS_COMPLETED else "not_completed"
        node_id = self.next_of(ev["id"], port)
        for _ in range(MAX_WALK):
            if node_id is None:
                break
            n = self.nodes[node_id]
            if BLOCKS[n["type"]]["group"] != "action":
                break
            self.act(n)
            node_id = self.next_of(node_id, "next")


# ------------------------------------------------------------------ public API used by main.py
def start(workflow: dict, customer: dict, business,
          otp_sender: Callable[[dict], bool] | None = None, inbound: bool = False) -> tuple[dict, dict]:
    """workflow = {"id", "name", "graph"}. Returns (state, first utterance)."""
    state = dialogue.new_state(customer.get("language", "en"))
    state.update(step="start", flow="workflow",
                 wf={"id": workflow["id"], "name": workflow["name"], "graph": workflow["graph"], "node": None,
                     "awaiting": None, "fails": 0, "vars": {}, "path": [], "effects": [],
                     "lang_auto": bool(customer.get("lang_auto")), "inbound": inbound})
    if customer.get("lang_source"):
        state["lang_source"] = customer["lang_source"]
    run = Run(state, customer, business, otp_sender)
    utt = run.start()
    if state["ended"]:
        run.after_call()
    return state, utt


def handle(state: dict, customer: dict, business, text: str, confidence: float | None = None, silence: bool = False,
           otp_sender: Callable[[dict], bool] | None = None) -> tuple[dict, dict, str]:
    run = Run(state, customer, business, otp_sender)
    utt, note = run.handle(text, confidence, silence)
    if state["ended"]:
        run.after_call()
    return state, utt, note


def ended_outside(state: dict) -> None:
    """The call ended without the engine (hang-up, dial failure): still run the after-call actions."""
    if state.get("wf"):
        state["wf"].pop("pending", None)   # hung up during a read-back: the number is not kept
        Run(state, {}, "").after_call()


def take_effects(state: dict) -> list[dict]:
    effects = state.get("wf", {}).get("effects", [])
    if effects:
        state["wf"]["effects"] = []
    return effects


# ------------------------------------------------------------------ ready-made workflows
def _n(i, t, x, y, **config):
    return {"id": i, "type": t, "x": x, "y": y, "config": config}


def _e(a, port, b):
    return {"from": a, "port": port, "to": b}


TEMPLATES = {
    "kyc": {
        "sector": "banking", "name": "KYC confirmation", "description": "Consent, date of birth (PAN if it does not match), confirm name and address; ring back if not completed.",
        "graph": {"nodes": [
            _n("t1", "trigger.manual", 40, 60), _n("t2", "trigger.csv_upload", 40, 180),
            _n("g", "call.greet", 300, 120), _n("c", "call.consent", 540, 120),
            _n("d", "call.verify_dob", 780, 60), _n("p", "call.verify_pan", 780, 240),
            _n("nm", "call.confirm_field", 1020, 60, field="name"), _n("ad", "call.confirm_field", 1260, 60, field="address"),
            _n("ok", "call.end", 1500, 60, status=dialogue.STATUS_COMPLETED),
            _n("no", "call.end", 780, 400, status=dialogue.STATUS_REFUSED), _n("h", "call.handoff", 1020, 300),
            _n("ev", "event.call_ended", 40, 420), _n("cb", "action.schedule_callback", 300, 480, minutes=120)],
            "edges": [_e("t1", "next", "g"), _e("t2", "next", "g"), _e("g", "next", "c"), _e("c", "yes", "d"),
                      _e("c", "no", "no"), _e("d", "match", "nm"), _e("d", "mismatch", "p"), _e("p", "match", "nm"),
                      _e("p", "mismatch", "h"), _e("nm", "confirmed", "ad"), _e("nm", "corrected", "ad"),
                      _e("ad", "confirmed", "ok"), _e("ad", "corrected", "ok"), _e("ev", "not_completed", "cb")]},
    },
    "emi": {
        "sector": "banking", "name": "EMI reminder", "description": "Reminds about the EMI, asks if they can pay on time, notes a date if not.",
        "graph": {"nodes": [
            _n("t1", "trigger.schedule", 40, 60, time="10:00", days=DAYS[:6], status="Pending"),
            _n("t2", "trigger.manual", 40, 200),
            _n("g", "call.greet", 300, 120), _n("c", "call.consent", 540, 120),
            _n("d", "call.verify_dob", 780, 120),
            _n("s", "call.say", 1020, 60, text={"en": "This is a friendly reminder that your loan EMI with {business} is due this week.",
                                                 "hi": "यह याद दिलाने के लिए है कि {business} के साथ आपके लोन की EMI इस हफ्ते देय है।",
                                                 "kn": "{business} ನಲ್ಲಿ ನಿಮ್ಮ ಸಾಲದ EMI ಈ ವಾರ ಕಟ್ಟಬೇಕಾಗಿದೆ ಎಂದು ನೆನಪಿಸಲು ಕರೆ ಮಾಡಿದ್ದೇವೆ."}),
            _n("q", "call.ask_yes_no", 1260, 60, save_as="can_pay",
               text={"en": "Will you be able to pay it on time?", "hi": "क्या आप समय पर भुगतान कर पाएँगे?",
                     "kn": "ನೀವು ಸಮಯಕ್ಕೆ ಸರಿಯಾಗಿ ಕಟ್ಟಲು ಸಾಧ್ಯವೇ?"}),
            _n("w", "call.ask_text", 1500, 200, save_as="pay_date",
               text={"en": "No problem. On which date will you be able to pay?", "hi": "कोई बात नहीं। आप किस तारीख तक भुगतान कर पाएँगे?",
                     "kn": "ಪರವಾಗಿಲ್ಲ. ಯಾವ ದಿನಾಂಕದೊಳಗೆ ಕಟ್ಟಬಹುದು?"}),
            _n("ok", "call.end", 1740, 60, status=dialogue.STATUS_COMPLETED,
               text={"en": "Thank you, {first_name}. Have a good day. Goodbye.", "hi": "धन्यवाद, {first_name}। आपका दिन शुभ हो। नमस्ते।",
                     "kn": "ಧನ್ಯವಾದಗಳು, {first_name}. ಶುಭ ದಿನ. ನಮಸ್ಕಾರ."}),
            _n("st", "action.set_status", 1740, 220, status=dialogue.STATUS_NEEDS_HUMAN),
            _n("h", "call.handoff", 1020, 280), _n("no", "call.end", 780, 320, status=dialogue.STATUS_REFUSED)],
            "edges": [_e("t1", "next", "g"), _e("t2", "next", "g"), _e("g", "next", "c"), _e("c", "yes", "d"),
                      _e("c", "no", "no"), _e("d", "match", "s"), _e("d", "mismatch", "h"), _e("s", "next", "q"),
                      _e("q", "yes", "ok"), _e("q", "no", "w"), _e("w", "next", "st"), _e("st", "next", "ok")]},
    },
    "rekyc": {
        "sector": "broking", "name": "Re-KYC address update", "description": "For customers who moved: SMS code check, then confirm the address only.",
        "graph": {"nodes": [
            _n("t1", "trigger.manual", 40, 60), _n("t2", "trigger.missed_call", 40, 180),
            _n("g", "call.greet", 300, 120), _n("c", "call.consent", 540, 120),
            _n("o", "call.send_code", 780, 60), _n("ad", "call.confirm_field", 1020, 60, field="address"),
            _n("ok", "call.end", 1260, 60, status=dialogue.STATUS_COMPLETED),
            _n("h", "call.handoff", 1020, 240), _n("no", "call.end", 780, 300, status=dialogue.STATUS_REFUSED),
            _n("ev", "event.call_ended", 40, 400), _n("cb", "action.schedule_callback", 300, 460, minutes=240)],
            "edges": [_e("t1", "next", "g"), _e("t2", "next", "g"), _e("g", "next", "c"), _e("c", "yes", "o"),
                      _e("c", "no", "no"), _e("o", "verified", "ad"), _e("o", "failed", "h"),
                      _e("ad", "confirmed", "ok"), _e("ad", "corrected", "ok"), _e("ev", "not_completed", "cb")]},
    },
}


# ------------------------------------------------------------------ sectors, ready-made flows and preset cards
SECTORS = {
    "banking": "Banking & NBFC", "microfinance": "Microfinance (MFI)", "insurance": "Insurance",
    "broking": "Stock broking & wealth", "telecom": "Telecom & utilities", "healthcare": "Healthcare",
    "education": "Education", "general": "Any business",
}


def _script(sector: str, name: str, description: str, steps: list, triggers=("trigger.manual",),
            verify: str | None = "call.verify_dob", retry_minutes: int | None = 240) -> dict:
    """A straight-line flow: triggers -> greeting -> consent -> (identity check) -> steps -> goodbye.

    steps: ("say", text) | ("yesno", text, save_as, on_no) | ("text", text, save_as)
    on_no: "handoff" (staff call back), "end" (polite goodbye) or "continue"."""
    nodes, edges, x = [], [], 300
    for i, t in enumerate(triggers):
        nodes.append(_n(f"t{i}", t, 40, 60 + 140 * i))
        edges.append(_e(f"t{i}", "next", "g"))
    nodes += [_n("g", "call.greet", x, 120), _n("c", "call.consent", x + 240, 120),
              _n("no", "call.end", x + 240, 330, status=dialogue.STATUS_REFUSED), _n("h", "call.handoff", x + 480, 330)]
    edges += [_e("g", "next", "c"), _e("c", "no", "no")]
    prev, port, x = "c", "yes", x + 480
    if verify:
        nodes.append(_n("v", verify, x, 120))
        edges += [_e(prev, port, "v"), _e("v", "mismatch", "h")]
        prev, port, x = "v", "match", x + 240
    for i, st in enumerate(steps):
        nid = f"s{i}"
        if st[0] == "say":
            nodes.append(_n(nid, "call.say", x, 120, text=st[1]))
        elif st[0] == "yesno":
            nodes.append(_n(nid, "call.ask_yes_no", x, 120, text=st[1], save_as=st[2]))
        else:
            nodes.append(_n(nid, "call.ask_text", x, 120, text=st[1], save_as=st[2]))
        edges.append(_e(prev, port, nid))
        if st[0] == "yesno":
            if st[3] == "handoff":
                edges.append(_e(nid, "no", "h"))
            elif st[3] == "end":
                nodes.append(_n(f"{nid}e", "call.end", x, 330, status=dialogue.STATUS_COMPLETED))
                edges.append(_e(nid, "no", f"{nid}e"))
            else:
                edges.append(_e(nid, "no", f"s{i + 1}" if i + 1 < len(steps) else "ok"))
            prev, port = nid, "yes"
        else:
            prev, port = nid, "next"
        x += 240
    nodes.append(_n("ok", "call.end", x, 120, status=dialogue.STATUS_COMPLETED))
    edges.append(_e(prev, port, "ok"))
    if retry_minutes:
        nodes += [_n("ev", "event.call_ended", 40, 480), _n("cb", "action.schedule_callback", 300, 520, minutes=retry_minutes)]
        edges.append(_e("ev", "not_completed", "cb"))
    return {"sector": sector, "name": name, "description": description, "graph": {"nodes": nodes, "edges": edges}}


def _t(en: str, hi: str = "", kn: str = "") -> dict:
    return {k: v for k, v in {"en": en, "hi": hi, "kn": kn}.items() if v}


TEMPLATES.update({
    "loan_disbursal": _script("banking", "Loan disbursal welcome", "Welcomes a new borrower, confirms the loan and the EMI date.", [
        ("yesno", _t("Your loan from {business} has been disbursed. Have you received the amount in your account?",
                     "{business} से आपका लोन जारी हो गया है। क्या राशि आपके खाते में आ गई है?",
                     "{business} ನಿಂದ ನಿಮ್ಮ ಸಾಲ ಬಿಡುಗಡೆಯಾಗಿದೆ. ಮೊತ್ತ ನಿಮ್ಮ ಖಾತೆಗೆ ಬಂದಿದೆಯೇ?"), "received", "handoff"),
        ("yesno", _t("Do you know the date your monthly EMI will be collected?", "क्या आपको पता है कि आपकी मासिक EMI किस तारीख को कटेगी?",
                     "ನಿಮ್ಮ ತಿಂಗಳ EMI ಯಾವ ದಿನಾಂಕದಂದು ಕಡಿತವಾಗುತ್ತದೆ ಎಂದು ಗೊತ್ತೇ?"), "knows_emi_date", "continue"),
        ("say", _t("We will also send the EMI schedule by SMS. Please keep enough balance before that date.",
                   "हम EMI की तारीखें SMS से भी भेजेंगे। कृपया उस तारीख से पहले खाते में पर्याप्त राशि रखें।",
                   "EMI ವೇಳಾಪಟ್ಟಿಯನ್ನು SMS ಮೂಲಕವೂ ಕಳುಹಿಸುತ್ತೇವೆ. ದಯವಿಟ್ಟು ಆ ದಿನಾಂಕಕ್ಕೆ ಮೊದಲು ಸಾಕಷ್ಟು ಹಣ ಇಡಿ.")),
    ], triggers=("trigger.manual", "trigger.csv_upload")),
    "mfi_meeting": _script("microfinance", "Group meeting reminder", "Reminds a member about the centre meeting and repayment.", [
        ("say", _t("This is a reminder about your group's centre meeting this week, where the repayment is collected.",
                   "यह इस हफ्ते आपके समूह की केंद्र बैठक की याद दिलाने के लिए है, जहाँ किस्त जमा होती है।",
                   "ಈ ವಾರ ನಿಮ್ಮ ಗುಂಪಿನ ಕೇಂದ್ರ ಸಭೆ ಇದೆ, ಅಲ್ಲಿ ಕಂತು ಸಂಗ್ರಹಿಸಲಾಗುತ್ತದೆ ಎಂದು ನೆನಪಿಸುತ್ತಿದ್ದೇವೆ.")),
        ("yesno", _t("Will you attend the meeting?", "क्या आप बैठक में आएँगे?", "ನೀವು ಸಭೆಗೆ ಬರುತ್ತೀರಾ?"), "will_attend", "continue"),
        ("yesno", _t("Will you be able to pay this week's instalment?", "क्या आप इस हफ्ते की किस्त दे पाएँगे?",
                     "ಈ ವಾರದ ಕಂತು ಕಟ್ಟಲು ಸಾಧ್ಯವೇ?"), "can_pay", "handoff"),
    ], triggers=("trigger.manual", "trigger.schedule"), verify=None, retry_minutes=120),
    "insurance_renewal": _script("insurance", "Policy renewal", "Reminds about the renewal date and checks the nominee.", [
        ("say", _t("Your {business} policy is due for renewal soon. Renewing on time keeps your cover active.",
                   "आपकी {business} पॉलिसी का नवीनीकरण जल्द होना है। समय पर नवीनीकरण से आपका कवर जारी रहता है।",
                   "ನಿಮ್ಮ {business} ಪಾಲಿಸಿಯ ನವೀಕರಣ ಶೀಘ್ರದಲ್ಲಿದೆ. ಸಮಯಕ್ಕೆ ನವೀಕರಿಸಿದರೆ ವಿಮೆ ಮುಂದುವರಿಯುತ್ತದೆ.")),
        ("yesno", _t("Would you like to renew the policy?", "क्या आप पॉलिसी का नवीनीकरण करना चाहेंगे?",
                     "ಪಾಲಿಸಿಯನ್ನು ನವೀಕರಿಸಲು ಬಯಸುವಿರಾ?"), "will_renew", "handoff"),
        ("yesno", _t("Is your nominee still the same person?", "क्या आपका नामांकित व्यक्ति अब भी वही है?",
                     "ನಿಮ್ಮ ನಾಮನಿರ್ದೇಶಿತರು ಅದೇ ವ್ಯಕ್ತಿಯೇ?"), "nominee_same", "handoff"),
    ]),
    "insurance_claim": _script("insurance", "Claim status update", "Tells the customer their claim is being processed and notes questions.", [
        ("say", _t("We have received your claim and it is being processed.", "हमें आपका दावा मिल गया है और उस पर काम हो रहा है।",
                   "ನಿಮ್ಮ ಕ್ಲೇಮ್ ನಮಗೆ ಸಿಕ್ಕಿದೆ, ಅದರ ಪ್ರಕ್ರಿಯೆ ನಡೆಯುತ್ತಿದೆ.")),
        ("text", _t("Is there anything you would like us to know about the claim?", "क्या दावे के बारे में आप हमें कुछ बताना चाहेंगे?",
                    "ಕ್ಲೇಮ್ ಬಗ್ಗೆ ನಮಗೆ ಏನಾದರೂ ತಿಳಿಸಲು ಬಯಸುವಿರಾ?"), "claim_note"),
    ]),
    "telecom_reverify": _script("telecom", "SIM re-verification", "Checks the connection is still used by the customer and confirms the address.", [
        ("yesno", _t("Are you still using this mobile connection yourself?", "क्या यह मोबाइल कनेक्शन अब भी आप ही इस्तेमाल करते हैं?",
                     "ಈ ಮೊಬೈಲ್ ಸಂಪರ್ಕವನ್ನು ಈಗಲೂ ನೀವೇ ಬಳಸುತ್ತಿದ್ದೀರಾ?"), "own_use", "handoff"),
    ], verify="call.verify_dob"),
    "clinic_appointment": _script("healthcare", "Appointment confirmation", "Confirms tomorrow's appointment; offers to reschedule.", [
        ("yesno", _t("You have an appointment with us tomorrow. Will you be able to come?", "कल हमारे यहाँ आपका अपॉइंटमेंट है। क्या आप आ पाएँगे?",
                     "ನಾಳೆ ನಮ್ಮಲ್ಲಿ ನಿಮ್ಮ ಭೇಟಿ ನಿಗದಿಯಾಗಿದೆ. ಬರಲು ಸಾಧ್ಯವೇ?"), "will_come", "continue"),
        ("text", _t("Which day suits you better?", "आपके लिए कौन सा दिन ठीक रहेगा?", "ನಿಮಗೆ ಯಾವ ದಿನ ಅನುಕೂಲ?"), "preferred_day"),
    ], verify=None, retry_minutes=60),
    "fee_reminder": _script("education", "Fee reminder", "Reminds a parent about the term fee and notes when they will pay.", [
        ("say", _t("This is a reminder that the term fee at {business} is due this month.",
                   "यह याद दिलाने के लिए है कि {business} की टर्म फीस इस महीने देय है।",
                   "{business} ನ ಅವಧಿ ಶುಲ್ಕ ಈ ತಿಂಗಳು ಕಟ್ಟಬೇಕಾಗಿದೆ ಎಂದು ನೆನಪಿಸುತ್ತಿದ್ದೇವೆ.")),
        ("text", _t("By which date will you be able to pay?", "आप किस तारीख तक भुगतान कर पाएँगे?", "ಯಾವ ದಿನಾಂಕದೊಳಗೆ ಕಟ್ಟಬಹುದು?"), "pay_date"),
    ], triggers=("trigger.manual", "trigger.schedule"), verify=None),
    "feedback": _script("general", "Customer feedback", "Asks if the customer is happy and notes what to improve.", [
        ("yesno", _t("Are you happy with our service?", "क्या आप हमारी सेवा से संतुष्ट हैं?", "ನಮ್ಮ ಸೇವೆಯಿಂದ ನಿಮಗೆ ತೃಪ್ತಿ ಇದೆಯೇ?"), "happy", "continue"),
        ("text", _t("What is one thing we could do better?", "हम क्या बेहतर कर सकते हैं?", "ನಾವು ಯಾವುದನ್ನು ಇನ್ನೂ ಚೆನ್ನಾಗಿ ಮಾಡಬಹುದು?"), "improve"),
    ], verify=None, retry_minutes=None),
})
# The finale demo: a farmer completes a loan application on one call, in Kannada. Account number read back (and
# corrected if wrong), only the last 4 of Aadhaar, an open question the model explains, the record in the admin app.
_loan = _script("banking", "Loan application check", "Confirms a loan application by phone: account number read "
                "back for correction, last 4 of Aadhaar only, and the loan purpose.", [
    ("say", _t("I will check your loan application now. It takes about two minutes.",
               "अब मैं आपका लोन आवेदन जाँच लेती हूँ। इसमें लगभग दो मिनट लगेंगे।",
               "ಈಗ ನಿಮ್ಮ ಸಾಲದ ಅರ್ಜಿಯನ್ನು ಪರಿಶೀಲಿಸುತ್ತೇನೆ. ಸುಮಾರು ಎರಡು ನಿಮಿಷ ಆಗುತ್ತದೆ.")),
    ("text", _t("What will you use the loan for?", "आप लोन किस काम के लिए लेंगे?", "ಸಾಲವನ್ನು ಯಾವುದಕ್ಕೆ ಬಳಸುತ್ತೀರಿ?"), "purpose"),
], triggers=("trigger.manual", "trigger.csv_upload"))
_g = _loan["graph"]
_steps = [n for n in _g["nodes"] if n["id"] in ("s0", "s1")]
_acct = _n("acct", "call.ask_detail", 0, 120, save_as="account", rule="digits", length=0, readback="yes",
           text=_t("Please tell me your bank account number, slowly, one digit at a time.",
                   "कृपया अपना बैंक खाता नंबर धीरे-धीरे, एक-एक अंक बोलिए।",
                   "ದಯವಿಟ್ಟು ನಿಮ್ಮ ಬ್ಯಾಂಕ್ ಖಾತೆ ಸಂಖ್ಯೆಯನ್ನು ನಿಧಾನವಾಗಿ, ಒಂದೊಂದೇ ಅಂಕಿಯಾಗಿ ಹೇಳಿ."))
_aad = _n("aad", "call.ask_detail", 0, 120, save_as="aadhaar_last4", rule="aadhaar_last4", readback="yes",
          text=_t("Now only the last 4 digits of your Aadhaar number, please. Never the full number.",
                  "अब कृपया अपने आधार नंबर के सिर्फ़ आख़िरी 4 अंक बताइए। पूरा नंबर कभी नहीं।",
                  "ಈಗ ನಿಮ್ಮ ಆಧಾರ್ ಸಂಖ್ಯೆಯ ಕೊನೆಯ 4 ಅಂಕಿಗಳನ್ನು ಮಾತ್ರ ಹೇಳಿ. ಪೂರ್ತಿ ಸಂಖ್ಯೆ ಎಂದಿಗೂ ಬೇಡ."))
# insert: s0 (say) -> acct -> aad -> s1 (purpose)
for _e_ in _g["edges"]:
    if _e_["from"] == "s0" and _e_["to"] == "s1":
        _e_["to"] = "acct"
_g["nodes"] += [_acct, _aad]
_g["edges"] += [_e("acct", "next", "aad"), _e("aad", "next", "s1")]
# Kept apart from TEMPLATES (which the scenario suites run one by one and fuzz over), so adding the demo flow leaves
# those suites exactly as they were. The builder offers both (all_templates()).
DEMO_TEMPLATES = {"loan_application": _loan}


def all_templates() -> dict:
    return {**TEMPLATES, **DEMO_TEMPLATES}

for _k in ("emi", "kyc", "rekyc"):
    TEMPLATES[_k].setdefault("sector", "banking")


# Same rules as tidy() in web/js/workflows.js: one column per step, wrapping into rows of four,
# triggers' flow first, then the after-call chain, then anything not linked.
COL_W, ROW_H, WRAP, BAND_GAP, SECTION_GAP = 290, 168, 4, 64, 110


def layout(graph: dict) -> dict:
    nodes = graph["nodes"]
    by_id = {n["id"]: n for n in nodes}

    def outgoing(nid):
        ports = BLOCKS[by_id[nid]["type"]]["ports"]
        es = [e for e in graph["edges"] if e["from"] == nid and e["to"] in by_id]
        return sorted(es, key=lambda e: ports.index(e["port"]) if e["port"] in ports else 99)

    placed: set = set()
    top = 40

    def section(roots):
        nonlocal top
        depth, order, queue = {}, [], []
        for r in roots:
            if r["id"] not in placed:
                placed.add(r["id"]); depth[r["id"]] = 0; queue.append(r["id"])
        while queue:
            nid = queue.pop(0)
            order.append(nid)
            for e in outgoing(nid):
                if e["to"] not in placed:
                    placed.add(e["to"]); depth[e["to"]] = depth[nid] + 1; queue.append(e["to"])
        if not order:
            return
        rows, at = {}, {}
        for nid in order:
            d = depth[nid]
            at[nid] = (d, rows.get(d, 0))
            rows[d] = rows.get(d, 0) + 1
        bands = max(depth.values()) // WRAP + 1
        band_top, y = [], top
        for b in range(bands):
            band_top.append(y)
            y += max([1] + [rows.get(b * WRAP + c, 0) for c in range(WRAP)]) * ROW_H + BAND_GAP
        for nid, (d, r) in at.items():
            by_id[nid]["x"] = 40 + (d % WRAP) * COL_W
            by_id[nid]["y"] = band_top[d // WRAP] + r * ROW_H
        top = y - BAND_GAP + SECTION_GAP

    group = lambda n: BLOCKS[n["type"]]["group"]  # noqa: E731
    section([n for n in nodes if group(n) == "trigger"])
    section([n for n in nodes if group(n) == "event"])
    section([n for n in nodes if n["id"] not in placed])
    return graph


for _tpl in all_templates().values():
    layout(_tpl["graph"])


def preset_cards() -> list[dict]:
    """Ready-made, pre-filled blocks per sector: every custom line in the sector flows, plus the general ones."""
    cards, seen = [], set()
    for key, t in TEMPLATES.items():
        for n in t["graph"]["nodes"]:
            if n["type"] not in ("call.say", "call.ask_yes_no", "call.ask_text"):
                continue
            en = _text_of(n["config"].get("text")).get("en", "")
            if not en or en in seen:
                continue
            seen.add(en)
            short = re.sub(r"\s+", " ", en)
            cards.append({"id": f"preset:{key}:{n['id']}", "sector": t["sector"], "kind": "block", "preset": True,
                          "name": short if len(short) <= 48 else short[:46] + "…", "from": t["name"],
                          "block": {"type": n["type"], "config": n["config"]}})
    return cards


def clean_card_block(block) -> dict:
    """A user-made card: one configured call step or action (never a trigger or event)."""
    if not isinstance(block, dict) or block.get("type") not in BLOCKS:
        raise WorkflowError("Pick a block for the card")
    if BLOCKS[block["type"]]["group"] not in ("call", "action"):
        raise WorkflowError("Cards can hold call steps and actions only")
    probe = {"nodes": [{"id": "t", "type": "trigger.manual", "x": 0, "y": 0, "config": {}},
                       {"id": "b", "type": block["type"], "x": 0, "y": 0, "config": block.get("config") or {}}],
             "edges": [{"from": "t", "port": "next", "to": "b"}]}
    problems = [e for e in validate(probe) if "no steps" not in e]
    if problems:
        raise WorkflowError(problems[0])
    return {"type": block["type"], "config": block.get("config") or {}}
