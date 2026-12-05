from .validation import choice, keys, line, records, ref, string_list


def validate(f, ids):
    keys(f, "decision_owner", "in_scope", "out_of_scope", "requirements")
    line(f["decision_owner"], "decision_owner")
    string_list(f["in_scope"], "in_scope")
    string_list(f["out_of_scope"], "out_of_scope")
    if {s.strip().casefold() for s in f["in_scope"]} & {
        s.strip().casefold() for s in f["out_of_scope"]
    }:
        raise ValueError("Scope cannot be both included and excluded")
    for r in records(f, "requirements", "id", ("id", "behavior", "state", "source")):
        line(r["behavior"], "behavior")
        choice(r["state"], ("agreed", "unresolved"), "state")
        ref(r["source"], ids)


def gate(f):
    return (
        "HOLD_FOR_CLARIFICATION"
        if any(r["state"] == "unresolved" for r in f["requirements"])
        else "READY_FOR_ENGINEERING_REVIEW"
    )


def table(f):
    return ["ID", "Requested behavior", "Agreement", "Evidence"], [
        [r["id"], r["behavior"], r["state"], r["source"]] for r in f["requirements"]
    ]
