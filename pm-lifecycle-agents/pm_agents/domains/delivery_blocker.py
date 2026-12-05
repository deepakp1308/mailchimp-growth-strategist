from .validation import choice, day, keys, line, records, ref, require


def validate(f, ids):
    keys(f, "as_of", "blockers")
    snapshot = day(f["as_of"])
    for b in records(
        f,
        "blockers",
        "id",
        (
            "id",
            "summary",
            "owner",
            "raised",
            "due",
            "state",
            "source",
            "closure_source",
        ),
    ):
        line(b["summary"], "summary")
        require(
            isinstance(b["owner"], str), "owner must be text; blank means unassigned"
        )
        if b["owner"]:
            line(b["owner"], "owner")
        require(
            day(b["raised"]) <= snapshot and day(b["due"]) >= day(b["raised"]),
            "Invalid raised or due date",
        )
        choice(b["state"], ("open", "closed"), "state")
        ref(b["source"], ids)
        if b["state"] == "closed":
            ref(b["closure_source"], ids)
            require(
                bool(b["owner"].strip()) and b["closure_source"] != b["source"],
                "Closure requires an owner and separate closure evidence",
            )
        else:
            require(
                b["closure_source"] is None,
                "An open blocker cannot have a closure record",
            )


def disposition(b, f):
    if b["state"] == "closed":
        return "closed with evidence"
    if not b["owner"].strip():
        return "assign owner"
    if day(b["due"]) < day(f["as_of"]):
        return "escalate overdue"
    return "follow up"


def gate(f):
    states = {disposition(b, f) for b in f["blockers"]}
    if states & {"assign owner", "escalate overdue"}:
        return "ESCALATE"
    return "CLOSED_WITH_EVIDENCE" if states == {"closed with evidence"} else "FOLLOW_UP"


def table(f):
    return [
        "Blocker",
        "Owner",
        "Due",
        "Days open at snapshot",
        "Disposition",
        "Evidence",
    ], [
        [
            b["id"],
            b["owner"] or "Unassigned",
            b["due"],
            (day(f["as_of"]) - day(b["raised"])).days
            if b["state"] == "open"
            else "Closed",
            disposition(b, f),
            b["closure_source"] or b["source"],
        ]
        for b in f["blockers"]
    ]
