from .validation import keys, line, string_list


def validate(f, ids):
    keys(f, "user_job", "approaches", "constraints", "observable_success")
    for k in ["user_job", "observable_success"]:
        line(f[k], k)
    string_list(f["approaches"], "approaches", 0)
    if len(f["approaches"]) not in (0, 2):
        raise ValueError(
            "Provide no approaches for ideation or two distinct approaches for a paired comparison"
        )
    string_list(f["constraints"], "constraints")


def gate(f):
    return "READY_FOR_CONCEPT_TEST"


def table(f):
    return ["Alternative", "Same user job", "Shared observable task"], [
        [a, f["user_job"], f["observable_success"]]
        for a in (f["approaches"] or ["Generate option A", "Generate option B"])
    ]
