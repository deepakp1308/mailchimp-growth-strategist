from .validation import keys, line, records, ref


def validate(f, ids):
    keys(f, "buyer", "alternative", "claims")
    line(f["buyer"], "buyer")
    line(f["alternative"], "alternative")
    for c in records(f, "claims", "id", ("id", "statement", "proof")):
        line(c["statement"], "statement")
        if c["proof"] is not None:
            ref(c["proof"], ids)


def gate(f):
    if not any(c["proof"] for c in f["claims"]):
        return "HOLD_FOR_PROOF"
    return "READY_FOR_BLIND_TEST"


def table(f):
    return ["Claim", "Proposed statement", "Proof supplied", "Allowed use"], [
        [
            c["id"],
            c["statement"],
            c["proof"] or "None",
            "Draft for testing" if c["proof"] else "Research hypothesis only",
        ]
        for c in f["claims"]
    ]
