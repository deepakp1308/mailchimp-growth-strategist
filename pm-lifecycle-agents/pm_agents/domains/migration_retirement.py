from .validation import choice, flag, keys, line, number, records, ref, require


def validate(f, ids):
    keys(
        f,
        "requested_action",
        "sunset_owner",
        "recovery_tested",
        "min_task_success_pct",
        "max_critical_incidents",
        "cohorts",
    )
    choice(f["requested_action"], ("next_wave", "sunset"), "requested_action")
    line(f["sunset_owner"], "sunset_owner")
    flag(f["recovery_tested"])
    number(f["min_task_success_pct"], 1, 100, "min_task_success_pct")
    number(f["max_critical_incidents"], 0, 1000, "max_critical_incidents", True)
    for c in records(
        f,
        "cohorts",
        "id",
        (
            "id",
            "eligible",
            "migrated",
            "parity_complete",
            "attempts",
            "successes",
            "critical_incidents",
            "source",
        ),
    ):
        for k in [
            "eligible",
            "migrated",
            "attempts",
            "successes",
            "critical_incidents",
        ]:
            number(c[k], 0, 10**8, k, True)
        require(
            c["eligible"] > 0
            and c["migrated"] <= c["eligible"]
            and c["successes"] <= c["attempts"],
            "Cohort totals exceed their denominators",
        )
        flag(c["parity_complete"])
        ref(c["source"], ids)


def breached(c, f):
    return c["critical_incidents"] > f["max_critical_incidents"] or (
        c["attempts"] > 0
        and 100 * c["successes"] < f["min_task_success_pct"] * c["attempts"]
    )


def gate(f):
    cohorts = f["cohorts"]
    if any(breached(c, f) for c in cohorts):
        return "REVIEW_ROLLBACK"
    if not f["recovery_tested"] or any(not c["parity_complete"] for c in cohorts):
        return "HOLD_MIGRATION"
    if any(c["migrated"] and not c["attempts"] for c in cohorts):
        return "HOLD_FOR_MEASUREMENT"
    if f["requested_action"] == "sunset":
        if any(c["migrated"] < c["eligible"] or not c["attempts"] for c in cohorts):
            return "HOLD_SUNSET"
        return "READY_FOR_SUNSET_REVIEW"
    return "READY_FOR_WAVE_REVIEW"


def table(f):
    return [
        "Cohort",
        "Migrated / eligible",
        "Critical task successes / attempts",
        "Parity",
        "Incidents",
        "Evidence",
    ], [
        [
            c["id"],
            f"{c['migrated']} / {c['eligible']}",
            f"{c['successes']} / {c['attempts']}",
            "Complete" if c["parity_complete"] else "Open",
            c["critical_incidents"],
            c["source"],
        ]
        for c in f["cohorts"]
    ]
