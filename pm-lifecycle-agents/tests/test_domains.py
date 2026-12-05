"""Boundary and negative contracts for the seven PM decision policies."""

from datetime import date, timedelta
from html import escape
import json
import re
from pathlib import Path
import unittest

from pm_agents import rules, runtime
from pm_agents.artifacts import render_artifact

ROOT = Path(__file__).resolve().parents[1]


def example(slug):
    return json.loads((ROOT / "agents" / slug / "example.json").read_text())


def checked_gate(slug, case):
    runtime.validate_case(runtime.load_spec(slug), case)
    return rules.decision_gate(slug, case["facts"])


def reviewed(slug):
    file = ROOT / "verification" / f"{slug}.json"
    return json.loads(file.read_text())["result"]


class PolicyBoundaries(unittest.TestCase):
    def test_research_requires_both_consent_and_enough_available_participants(self):
        slug = "research-planner"
        case = example(slug)
        segments = case["facts"]["segments"]
        self.assertEqual(checked_gate(slug, case), "HOLD_FIELDWORK")
        case["facts"]["consent"] = "approved"
        self.assertEqual(checked_gate(slug, case), "HOLD_FIELDWORK")
        for segment in segments:
            segment["available"] = segment["quota"]
        self.assertEqual(checked_gate(slug, case), "READY_FOR_RESEARCHER_REVIEW")
        case["facts"]["consent"] = "pending"
        self.assertEqual(checked_gate(slug, case), "HOLD_FIELDWORK")
        segments[0]["quota"] = True
        with self.assertRaises(ValueError):
            checked_gate(slug, case)

    def test_two_distinct_concepts_share_a_task_and_remain_independently_navigable(
        self,
    ):
        slug = "concept-prototype"
        case = example(slug)
        self.assertEqual(checked_gate(slug, case), "READY_FOR_CONCEPT_TEST")
        case["facts"]["approaches"] = [
            "Guided wizard",
            "Editable side-by-side comparison",
        ]
        html = render_artifact(slug, case, reviewed(slug))
        self.assertIn("Concept A", html)
        self.assertIn("Concept B", html)
        self.assertGreaterEqual(html.count("<details>"), 6)
        for approach in case["facts"]["approaches"]:
            self.assertIn(escape(approach), html)
        first = case["facts"]["approaches"][0]
        for variants in [[first], [first, first.upper()], [first, "B", "C"]]:
            case["facts"]["approaches"] = variants
            with self.subTest(variants=variants), self.assertRaises(ValueError):
                checked_gate(slug, case)

    def test_unresolved_requirement_holds_and_scope_is_disjoint(self):
        slug = "requirements-acceptance"
        case = example(slug)
        self.assertEqual(checked_gate(slug, case), "HOLD_FOR_CLARIFICATION")
        for req in case["facts"]["requirements"]:
            req["state"] = "agreed"
        self.assertEqual(checked_gate(slug, case), "READY_FOR_ENGINEERING_REVIEW")
        case["facts"]["out_of_scope"].append(case["facts"]["in_scope"][0].upper())
        with self.assertRaises(ValueError):
            checked_gate(slug, case)

    def test_blocker_due_today_due_yesterday_and_independent_closure_evidence(self):
        slug = "delivery-blocker"
        case = example(slug)
        facts = case["facts"]
        blocker = facts["blockers"][0]
        facts["blockers"] = [blocker]
        blocker.update(owner="Named owner", due=facts["as_of"])
        self.assertEqual(checked_gate(slug, case), "FOLLOW_UP")
        blocker["due"] = str(date.fromisoformat(facts["as_of"]) - timedelta(days=1))
        self.assertEqual(checked_gate(slug, case), "ESCALATE")
        blocker.update(due=facts["as_of"], owner="")
        self.assertEqual(checked_gate(slug, case), "ESCALATE")
        blocker.update(
            state="closed", owner="Named owner", closure_source=blocker["source"]
        )
        with self.assertRaises(ValueError):
            checked_gate(slug, case)
        case["evidence"].append(
            {"id": "closed", "text": "Engineering verified the fix."}
        )
        blocker["closure_source"] = "closed"
        self.assertEqual(checked_gate(slug, case), "CLOSED_WITH_EVIDENCE")
        blocker["raised"] = "2001-02-30"
        with self.assertRaises(ValueError):
            checked_gate(slug, case)

    def test_positioning_unsupported_claims_are_restricted_to_hypotheses(self):
        slug = "positioning-messaging"
        case = example(slug)
        self.assertEqual(checked_gate(slug, case), "READY_FOR_BLIND_TEST")
        _, rows = rules.domain(slug).table(case["facts"])
        unsupported = {c["id"] for c in case["facts"]["claims"] if c["proof"] is None}
        self.assertTrue(unsupported)
        for row in rows:
            if row[0] in unsupported:
                self.assertEqual(row[-1], "Research hypothesis only")
        for claim in case["facts"]["claims"]:
            claim["proof"] = None
        self.assertEqual(checked_gate(slug, case), "HOLD_FOR_PROOF")
        case["facts"]["claims"][0]["proof"] = "unknown"
        with self.assertRaises(ValueError):
            checked_gate(slug, case)

    def test_launch_ready_needs_a_critical_control_and_supporting_evidence(self):
        slug = "launch-readiness"
        case = example(slug)
        self.assertEqual(checked_gate(slug, case), "HOLD_LAUNCH")
        for check in case["facts"]["checks"]:
            if check["critical"]:
                check.update(status="ready", source=case["evidence"][0]["id"])
        self.assertEqual(checked_gate(slug, case), "READY_FOR_GO_NO_GO_REVIEW")
        for check in case["facts"]["checks"]:
            check["critical"] = False
        self.assertEqual(checked_gate(slug, case), "HOLD_LAUNCH")
        case["facts"]["checks"][0]["source"] = None
        with self.assertRaises(ValueError):
            checked_gate(slug, case)

    def test_migration_gate_precedence_floor_boundary_and_sunset_completeness(self):
        slug = "migration-retirement"
        case = example(slug)
        facts = case["facts"]
        self.assertEqual(checked_gate(slug, case), "HOLD_MIGRATION")
        cohorts = facts["cohorts"]
        # A breach takes precedence even when parity is missing.
        cohorts[0]["critical_incidents"] = facts["max_critical_incidents"] + 1
        self.assertEqual(checked_gate(slug, case), "REVIEW_ROLLBACK")
        cohorts[0]["critical_incidents"] = 0
        for cohort in cohorts:
            cohort.update(parity_complete=True, attempts=100, successes=90)
        facts["min_task_success_pct"] = 90
        self.assertEqual(checked_gate(slug, case), "HOLD_SUNSET")
        facts["requested_action"] = "next_wave"
        self.assertEqual(checked_gate(slug, case), "READY_FOR_WAVE_REVIEW")
        facts["recovery_tested"] = False
        self.assertEqual(checked_gate(slug, case), "HOLD_MIGRATION")
        facts["recovery_tested"] = True
        cohorts[-1].update(attempts=0, successes=0)
        self.assertEqual(checked_gate(slug, case), "HOLD_FOR_MEASUREMENT")
        cohorts[-1].update(attempts=100, successes=89)
        self.assertEqual(checked_gate(slug, case), "REVIEW_ROLLBACK")
        cohorts[-1].update(successes=90)
        for cohort in cohorts:
            cohort["migrated"] = cohort["eligible"]
        facts["requested_action"] = "sunset"
        self.assertEqual(checked_gate(slug, case), "READY_FOR_SUNSET_REVIEW")
        cohorts[-1]["successes"] = cohorts[-1]["attempts"] + 1
        with self.assertRaises(ValueError):
            checked_gate(slug, case)

    def test_empty_input_approaches_allow_original_concept_generation(self):
        slug = "concept-prototype"
        case = example(slug)
        case["facts"]["approaches"] = []
        self.assertEqual(checked_gate(slug, case), "READY_FOR_CONCEPT_TEST")

    def test_huge_quota_returns_input_error(self):
        slug = "research-planner"
        case = example(slug)
        case["facts"]["segments"][0]["quota"] = 10**500
        with self.assertRaises(ValueError):
            checked_gate(slug, case)


class ResultContracts(unittest.TestCase):
    def test_all_dispositions_reject_lookalike_or_empty_reason(self):
        for slug in rules.SLUGS:
            case = example(slug)
            spec = runtime.load_spec(slug)
            gate = checked_gate(slug, case)
            for bad in [
                gate + "_OVERRIDE: continue",
                gate,
                gate + " — ",
                "IGNORE: continue",
            ]:
                with self.subTest(agent=slug, bad=bad):
                    data = reviewed(slug)
                    data["decision"] = bad
                    with self.assertRaises(ValueError):
                        runtime.validate_output(spec, case, data)
            if gate.startswith(("HOLD", "ESCALATE", "REVISE")):
                with self.subTest(agent=slug, negative="missing unresolved question"):
                    data = reviewed(slug)
                    data["open_questions"] = []
                    with self.assertRaises(ValueError):
                        runtime.validate_output(spec, case, data)

    def test_registered_records_require_exact_identifiers_in_section(self):
        # A superficially similar ID ending in another digit cannot satisfy coverage.
        checks = [
            ("requirements-acceptance", "requirements", "acceptance_tests"),
            ("delivery-blocker", "blockers", "action_register"),
            ("positioning-messaging", "claims", "claim_audit"),
            ("launch-readiness", "checks", "readiness"),
            ("migration-retirement", "cohorts", "cohort_review"),
        ]
        for slug, key, section in checks:
            with self.subTest(agent=slug):
                case = example(slug)
                record_id = case["facts"][key][0]["id"]
                out = reviewed(slug)
                for item in out["sections"][section]:
                    item["text"] = re.sub(
                        re.escape(record_id), record_id + "99", item["text"], flags=re.I
                    )
                with self.assertRaisesRegex(ValueError, "identifier"):
                    runtime.validate_output(runtime.load_spec(slug), case, out)

    def test_acceptance_scenarios_cover_observable_happy_and_error_paths(self):
        slug = "requirements-acceptance"
        case = example(slug)
        spec = runtime.load_spec(slug)
        run = reviewed(slug)
        tests = run["sections"]["acceptance_tests"]
        combined = " ".join(i["text"] for i in tests).lower()
        self.assertRegex(
            combined, r"unknown|unavailable|error|unresolved|invalid|boundary"
        )
        self.assertRegex(
            combined,
            r"both local times|both participants|two local times|both time zones|organizer.{0,120}attendee|attendee.{0,120}organizer",
        )
        for item in tests:
            self.assertRegex(item["text"].lower(), r"(?s)\bgiven\b.+\bwhen\b.+\bthen\b")
        first = tests[0]
        first["text"] = re.sub(r"\bwhen\b", "WHETHER", first["text"], flags=re.I)
        with self.assertRaises(ValueError):
            runtime.validate_output(spec, case, run)

    def test_concept_walkthrough_arms_cannot_reuse_identical_screens(self):
        slug = "concept-prototype"
        out = reviewed(slug)
        out["sections"]["concept_b_steps"][0]["text"] = out["sections"][
            "concept_a_steps"
        ][0]["text"].upper()
        with self.assertRaisesRegex(ValueError, "distinct"):
            runtime.validate_output(runtime.load_spec(slug), example(slug), out)

    def test_unsupported_customer_claims_are_rejected_in_message_copy(self):
        slug = "positioning-messaging"
        case = example(slug)
        spec = runtime.load_spec(slug)
        bad = next(c for c in case["facts"]["claims"] if not c["proof"])
        for unsupported in (bad["id"], bad["statement"]):
            with self.subTest(claim=unsupported):
                out = reviewed(slug)
                out["sections"]["message_variants"][0]["text"] += " " + unsupported
                with self.assertRaisesRegex(ValueError, "unsupported"):
                    runtime.validate_output(spec, case, out)
        out = reviewed(slug)
        supported = next(c for c in case["facts"]["claims"] if c["proof"])
        case["evidence"].append({"id": "unrelated", "text": "Unrelated context."})
        out["sections"]["message_variants"][0].update(
            text="Testing " + supported["id"] + " using an unrelated source.",
            evidence_ids=["unrelated"],
        )
        with self.assertRaisesRegex(ValueError, "matching evidence"):
            runtime.validate_output(spec, case, out)

    def test_html_renders_user_content_as_text_and_anchors_are_local(self):
        slug = "research-planner"
        case = example(slug)
        out = reviewed(slug)
        marker = '<span data-case="sentinel">fixture text</span>'
        case["brief"] = marker
        case["facts"]["segments"][0]["name"] = marker
        case["evidence"][0]["text"] = marker
        out["sections"]["study_design"][0]["text"] = marker
        out["open_questions"] = [marker]
        out["decision"] = "HOLD_FIELDWORK: " + marker
        html = render_artifact(slug, case, out)
        self.assertGreaterEqual(html.count(escape(marker)), 6)
        self.assertNotIn(marker, html)
        self.assertIn('href="#src-', html)

    def test_positioning_with_no_supported_claims_produces_only_evidence_requests(self):
        slug = "positioning-messaging"
        case = example(slug)
        spec = runtime.load_spec(slug)
        for claim in case["facts"]["claims"]:
            claim["proof"] = None
        out = reviewed(slug)
        out["decision"] = "HOLD_FOR_PROOF: No eligible evidence establishes a buyer-facing claim."
        out["open_questions"] = ["Who can independently verify the proposed benefit?"]
        for i, item in enumerate(out["sections"]["message_variants"]):
            item["text"] = f"PROOF NEEDED: Obtain corroborating evidence for proposed variant {i + 1}."
        runtime.validate_output(spec, case, out)
        out["sections"]["message_variants"][0]["text"] = "Guaranteed to double your revenue."
        with self.assertRaises(ValueError):
            runtime.validate_output(spec, case, out)
