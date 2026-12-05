import copy
import json
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from clearance import InputError, assess, calendar_day, read_case
from model_review import AS_OF, FIXTURE, build_input, check_reply, run_review


def sample():
    return read_case(FIXTURE)


def supported():
    data = sample()
    data["proposal"]["datasets"][0]["retention_days"] = 14
    data["evidence"][3]["excerpt"] = "Prior consent is required for episode-metadata."
    data["evidence"][4]["purpose"] = data["proposal"]["purpose"]
    return data


def report(data):
    return assess(data, calendar_day(AS_OF))


def get(data, key):
    return next(r for r in report(data)["ledger"] if r["id"] == key)


class ClearanceTests(unittest.TestCase):
    def test_fictional_pilot_summary(self):
        result = report(sample())
        self.assertEqual(result["decision"], "hold")
        self.assertEqual(result["counts"], {"hold": 2, "review": 1, "supported": 2})
        self.assertEqual(result["unused_evidence"], ["unused-write-scope"])
        self.assertTrue(all(r["owner"] and r["next_step"] for r in result["ledger"]))

    def test_all_evidence_still_requires_human(self):
        result = report(supported())
        self.assertEqual(result["decision"], "ready_for_human_review")
        self.assertEqual(result["human_decision"], "pending")

    def test_no_evidence(self):
        data = supported()
        data["evidence"] = []
        self.assertEqual(report(data)["counts"]["hold"], 5)

    def test_conditional_terms_need_interpretation(self):
        data = supported()
        data["evidence"][3]["excerpt"] = sample()["evidence"][3]["excerpt"]
        self.assertEqual(report(data)["decision"], "needs_human_review")
        self.assertEqual(get(data, "consent/episode-metadata")["status"], "review")

    def test_known_limit_wins_over_ambiguous_annotation(self):
        data = sample()
        copy_of_rule = dict(data["evidence"][2], id="alternate-retention",
                            excerpt="Apps may retain episode-metadata indefinitely in rare cases.")
        data["evidence"].append(copy_of_rule)
        self.assertEqual(get(data, "retention/episode-metadata")["status"], "hold")

    def test_required_prior_consent(self):
        data = supported()
        data["proposal"]["datasets"][0]["prior_consent"] = False
        self.assertEqual(get(data, "consent/episode-metadata")["status"], "hold")
        data["evidence"][3].update(value="optional", excerpt="Prior consent is optional for episode-metadata.")
        self.assertEqual(get(data, "consent/episode-metadata")["status"], "supported")

    def test_duration_boundaries(self):
        data = supported()
        data["proposal"]["access_days"] = 31
        self.assertEqual(get(data, "expiry/access-grant")["status"], "hold")
        data["proposal"]["datasets"][0]["retention_days"] = 15
        self.assertEqual(get(data, "retention/episode-metadata")["status"], "hold")

    def test_permission_denied_conflicting_unrequested(self):
        data = supported()
        deny = dict(data["evidence"][0], id="denial", value="deny",
                    excerpt="Apps must not request the episodes.read scope.")
        data["evidence"].append(deny)
        row = get(data, "permission/episodes.read")
        self.assertEqual(row["status"], "review")
        self.assertEqual(len(row["evidence"]), 2)
        data["evidence"].pop(0)
        self.assertEqual(get(data, "permission/episodes.read")["status"], "hold")

    def test_inapplicable_dates_sources_and_context(self):
        for field, bad in (("url", "http://docs.birchcast.example/terms"),
                           ("url", "https://docs.birchcast.example.other.example/terms"),
                           ("url", "https://docs.birchcast.example@unexpected.example/terms"),
                           ("url", "https://docs.birchcast.example/terms?credential=x"),
                           ("captured_on", "2026-12-06"), ("recheck_on", AS_OF),
                           ("provider", "other"), ("api", "legacy"), ("purpose", "other")):
            with self.subTest(field=field, bad=bad):
                data = supported()
                data["evidence"][0][field] = bad
                row = get(data, "permission/episodes.read")
                self.assertEqual(row["status"], "hold")
                self.assertEqual(row["evidence"][0]["quality"], "excluded")

    def test_stale_duplicate_preserved_with_active_rule(self):
        data = supported()
        data["evidence"].append(dict(data["evidence"][0], id="older", recheck_on=AS_OF))
        row = get(data, "permission/episodes.read")
        self.assertEqual(row["status"], "supported")
        self.assertEqual(sorted(e["quality"] for e in row["evidence"]), ["excluded", "usable"])

    def test_annotation_does_not_override_excerpt(self):
        substitutions = [(0, "Apps must not request the episodes.read scope."),
                         (0, "Apps may request the episodes.read.extra scope."),
                         (0, "Apps may request the episodes.read scope. Except for this pilot."),
                         (2, "Apps may retain episode-metadata for up to 40 days."),
                         (3, "Prior consent is optional for episode-metadata."),
                         (4, "Access grants expire after 30 hours.")]
        for i, excerpt in substitutions:
            with self.subTest(excerpt=excerpt):
                data = supported()
                data["evidence"][i]["excerpt"] = excerpt
                self.assertEqual(report(data)["decision"], "needs_human_review")

    def test_ambiguous_input_rejected(self):
        for make_invalid in (
            lambda d: d["evidence"].append(d["evidence"][0]),
            lambda d: d["proposal"].update(access_days=True),
            lambda d: d["proposal"].update(permissions=[]),
            lambda d: d["proposal"].update(public_docs_hosts=["127.0.0.1"]),
            lambda d: d["proposal"]["datasets"][0].update(retention_days=-1),
            lambda d: d["evidence"][1].update(captured_on="2026-02-31"),
            lambda d: d.update(decision="approved"),
        ):
            data = sample()
            make_invalid(data)
            with self.assertRaises(InputError):
                report(data)

    def test_json_entry_point(self):
        proc = subprocess.run([sys.executable, str(FIXTURE.parent.parent / "clearance.py"),
                               str(FIXTURE), "--as-of", AS_OF], text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout), report(sample()))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text('{"version":1,"version":2}', encoding="utf-8")
            with self.assertRaises(InputError):
                read_case(path)


class ModelBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.report, self.payload = build_input()
        self.reply = {"agenda": [{"control_id": c["id"],
                                  "question_key": next(iter(c["question_choices"])),
                                  "evidence_ids": [e["id"] for e in c["evidence"]]}
                                 for c in self.payload["unresolved_controls"]]}
        self.audit = {"model": "fixture", "tool_calls": 0, "response_sha256": "0" * 64, "usage": {}}

    def test_published_receipt_and_offline_ledger_are_reproducible(self):
        folder = FIXTURE.parent
        self.assertEqual(read_case(folder / "offline-ledger.json"), self.report)
        saved = read_case(folder / "openai-review.json")
        raw = (folder / "model-response.json").read_bytes()
        audit = saved["receipt"]
        self.assertEqual(hashlib.sha256(raw).hexdigest(), audit["response_sha256"])
        result = run_review(self.report, self.payload, "codex", None,
                            lambda *a: (json.loads(raw), audit))
        self.assertEqual(result, saved)

    def test_reordering_changes_only_advisory_agenda(self):
        self.reply["agenda"].reverse()
        result = run_review(self.report, self.payload, "codex", None, lambda *a: (self.reply, self.audit))
        self.assertEqual(result["decision"], "hold")
        self.assertEqual(result["human_decision"], "pending")
        self.assertEqual(result["review_agenda"][0]["control_id"], self.reply["agenda"][0]["control_id"])

    def test_model_cannot_clear_decision_omit_gap_or_invent_citations(self):
        for change in (
            lambda r: r.update(decision="ready_for_human_review"),
            lambda r: r.update(human_decision="approved"),
            lambda r: r["agenda"].pop(),
            lambda r: r["agenda"].append(r["agenda"][0]),
            lambda r: r["agenda"][0].update(evidence_ids=["invented"]),
            lambda r: r["agenda"][0].update(question_key="approve"),
        ):
            reply = copy.deepcopy(self.reply)
            change(reply)
            with self.assertRaises(InputError):
                check_reply(reply, self.payload)

    def test_tool_event_or_absent_audit_fails_closed(self):
        for value in (1, None, False):
            with self.assertRaises(InputError):
                run_review(self.report, self.payload, "codex", None,
                           lambda *a: (self.reply, dict(self.audit, tool_calls=value)))


if __name__ == "__main__":
    unittest.main()
