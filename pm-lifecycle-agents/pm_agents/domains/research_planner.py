from .validation import choice, keys, line, number, records, ref


def validate(f, ids):
    keys(f, "decision_owner", "consent", "segments")
    line(f["decision_owner"], "decision_owner")
    choice(f["consent"], ("approved", "pending"), "consent")
    for s in records(f, "segments", "name", ("name", "quota", "available", "source")):
        number(s["quota"], 1, 200, "quota", True)
        number(s["available"], 0, 100000, "available", True)
        ref(s["source"], ids)


def gate(f):
    if f["consent"] == "pending" or any(
        s["available"] < s["quota"] for s in f["segments"]
    ):
        return "HOLD_FIELDWORK"
    return "READY_FOR_RESEARCHER_REVIEW"


def table(f):
    return ["Recruitment segment", "Target", "Available", "Shortfall", "Evidence"], [
        [
            s["name"],
            s["quota"],
            s["available"],
            max(0, s["quota"] - s["available"]),
            s["source"],
        ]
        for s in f["segments"]
    ]
