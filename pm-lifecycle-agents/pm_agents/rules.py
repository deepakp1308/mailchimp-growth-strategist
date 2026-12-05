"""Domain policy is computed before inference and independently checked afterwards."""

from importlib import import_module
import re

SLUGS = (
    "research-planner",
    "concept-prototype",
    "requirements-acceptance",
    "delivery-blocker",
    "positioning-messaging",
    "launch-readiness",
    "migration-retirement",
)


def domain(slug):
    if slug not in SLUGS:
        raise ValueError("Unknown agent")
    return import_module(".domains." + slug.replace("-", "_"), __package__)


def validate_facts(slug, facts, evidence_ids):
    domain(slug).validate(facts, evidence_ids)


def decision_gate(slug, facts):
    return domain(slug).gate(facts)


def validate_result(slug, case, result):
    expected = decision_gate(slug, case["facts"])
    decision = result["decision"].strip()
    if not decision.startswith(expected) or (
        len(decision) > len(expected) and decision[len(expected)] not in " :—–-.\n"
    ):
        raise ValueError(
            f"Decision must begin with the computed disposition {expected}"
        )
    if not decision[len(expected) :].strip(" :.-–—"):
        raise ValueError("Give a reason for the disposition")
    if (
        expected.startswith(("HOLD", "ESCALATE", "REVISE"))
        and not result["open_questions"]
    ):
        raise ValueError(
            "Include an unresolved question for a held, escalated or revised disposition"
        )

    sections = result["sections"]
    facts = case["facts"]

    def mentions(text, identifier):
        return bool(
            re.search(
                r"(?<![\w-])" + re.escape(identifier) + r"(?![\w-])",
                text,
                re.IGNORECASE,
            )
        )

    def require_coverage(key, records):
        joined = " ".join(row["text"] for row in sections[key])
        for record in records:
            if not mentions(joined, record["id"]):
                raise ValueError(
                    f"Include the exact identifier {record['id']} in {key}"
                )

    if slug == "requirements-acceptance":
        require_coverage("acceptance_tests", facts["requirements"])
        for row in sections["acceptance_tests"]:
            if not re.search(
                r"\bgiven\b.+\bwhen\b.+\bthen\b", row["text"], re.I | re.S
            ):
                raise ValueError("Write each acceptance test as Given / When / Then")
        if not any(
            re.search(
                r"\b(error|failure|unknown|invalid|missing|empty|unavailable|denied|fails|timeout|boundary|absent|cannot|unsupported)\b",
                row["text"],
                re.I,
            )
            for row in sections["acceptance_tests"]
        ):
            raise ValueError(
                "Include a concrete error, failure or boundary acceptance test"
            )
    elif slug == "concept-prototype":

        def normalize(k):
            return {" ".join(x["text"].casefold().split()) for x in sections[k]}

        if normalize("concept_a_steps") & normalize("concept_b_steps"):
            raise ValueError("Both prototypes need distinct screen actions")
    elif slug == "delivery-blocker":
        require_coverage("action_register", facts["blockers"])
    elif slug == "positioning-messaging":
        claims = facts["claims"]
        require_coverage("claim_audit", claims)
        supported = [c for c in claims if c["proof"]]
        for row in sections["message_variants"]:
            if not supported and not row["text"].startswith("PROOF NEEDED:"):
                raise ValueError(
                    "Use PROOF NEEDED: placeholders until a claim has supporting proof"
                )
            if any(
                mentions(row["text"], c["id"])
                or c["statement"].casefold() in row["text"].casefold()
                for c in claims
                if not c["proof"]
            ):
                raise ValueError("A message variant uses an unsupported claim")
            if supported and not any(
                mentions(row["text"], c["id"]) and c["proof"] in row["evidence_ids"]
                for c in supported
            ):
                raise ValueError(
                    "Each variant needs a supported claim ID and its matching evidence ID"
                )
    elif slug == "launch-readiness":
        require_coverage("readiness", [c for c in facts["checks"] if c["critical"]])
    elif slug == "migration-retirement":
        require_coverage("cohort_review", facts["cohorts"])
