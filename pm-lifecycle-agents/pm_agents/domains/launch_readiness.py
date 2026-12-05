from .validation import choice, flag, keys, line, records, ref


def validate(f, ids):
    keys(f, "release_owner", "rollback_trigger", "rollback_owner", "checks")
    for k in ["release_owner", "rollback_trigger", "rollback_owner"]:
        line(f[k], k)
    for c in records(f, "checks", "id", ("id", "team", "critical", "status", "source")):
        line(c["team"], "team")
        flag(c["critical"])
        choice(c["status"], ("ready", "missing", "blocked"), "status")
        if c["status"] == "ready" or c["source"] is not None:
            ref(c["source"], ids)


def gate(f):
    if any(c["critical"] and c["status"] != "ready" for c in f["checks"]):
        return "HOLD_LAUNCH"
    if not any(c["critical"] for c in f["checks"]):
        return "HOLD_LAUNCH"
    return "READY_FOR_GO_NO_GO_REVIEW"


def table(f):
    return ["Control", "Team", "Critical", "Attested state", "Evidence"], [
        [
            c["id"],
            c["team"],
            "Yes" if c["critical"] else "No",
            c["status"],
            c["source"] or "Missing",
        ]
        for c in f["checks"]
    ]
