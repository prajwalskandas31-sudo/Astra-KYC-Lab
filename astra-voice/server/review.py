"""Staff review of corrections captured on calls. Pure functions over the call state dict.

A correction is never applied to the customer record by the call itself. Staff
approve or reject it here; only approval changes the record.
"""

PENDING = "Flagged for staff review"
APPROVED = "Approved by staff"
REJECTED = "Rejected by staff"
FIELDS = {"name", "address"}


def decide(state: dict, index: int, decision: str, reviewer: str, at: str) -> dict:
    """Mark correction `index` approved/rejected. Returns the correction. Raises ValueError."""
    if decision not in ("approve", "reject"):
        raise ValueError("decision must be 'approve' or 'reject'")
    corrections = state.get("corrections", [])
    if not 0 <= index < len(corrections):
        raise ValueError("no such correction")
    c = corrections[index]
    if c.get("status") != PENDING:
        raise ValueError("already reviewed")
    if c["field"] not in FIELDS:
        raise ValueError("unsupported field")
    c.update(status=APPROVED if decision == "approve" else REJECTED, reviewed_by=reviewer or "staff", reviewed_at=at)
    return c
