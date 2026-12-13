"""Operational metrics from finished calls. Pure: takes plain dicts, so it is easy to test."""

from collections import Counter

STATUSES = ("Completed", "Needs human", "No answer", "Refused", "Dial failed", "In progress")


def summarise(calls: list[dict], cost_per_human_call: float = 0.0, cost_per_astra_call: float = 0.0) -> dict:
    """Each call: {status, duration_seconds, language, corrections, unclear_turns, turns}."""
    n = len(calls)
    by_status = Counter(c["status"] for c in calls)
    done = [c for c in calls if c["status"] != "In progress"]
    durations = [c["duration_seconds"] for c in done if c.get("duration_seconds") is not None]
    per_lang: dict = {}
    for c in done:
        d = per_lang.setdefault(c["language"], {"calls": 0, "completed": 0, "handoff": 0, "unclear_turns": 0, "customer_turns": 0})
        d["calls"] += 1
        d["completed"] += c["status"] == "Completed"
        d["handoff"] += c["status"] == "Needs human"
        d["unclear_turns"] += c.get("unclear_turns", 0)
        d["customer_turns"] += c.get("customer_turns", 0)
    for d in per_lang.values():
        d["completion_rate"] = round(d["completed"] / d["calls"], 3) if d["calls"] else None
        d["unclear_rate"] = round(d["unclear_turns"] / d["customer_turns"], 3) if d["customer_turns"] else None
    completed = by_status["Completed"]
    return {
        "total_calls": n,
        "finished_calls": len(done),
        "by_status": {s: by_status.get(s, 0) for s in STATUSES},
        "completion_rate": round(completed / len(done), 3) if done else None,
        "handoff_rate": round(by_status["Needs human"] / len(done), 3) if done else None,
        "avg_duration_seconds": round(sum(durations) / len(durations), 1) if durations else None,
        "corrections_flagged": sum(c.get("corrections", 0) for c in calls),
        "per_language": per_lang,
        "estimated_saving": round(completed * (cost_per_human_call - cost_per_astra_call), 2)
        if cost_per_human_call else None,
    }
