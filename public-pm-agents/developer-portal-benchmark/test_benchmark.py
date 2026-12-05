import json
from pathlib import Path
import unittest

from benchmark import observation, prompt_input, run, score, validate


class PortalTests(unittest.TestCase):
    def setUp(self):
        self.case = json.loads(Path(__file__).with_name("example.json").read_text())
        self.pages = {"guide": {"text": "Send GET /v1/items to list items."}}
        self.answer = {"value": "GET /v1/items", "page": "guide", "quote": "GET /v1/items"}

    def grade(self, **changed):
        return observation("list", self.pages, "GET /v1/items", dict(self.answer, **changed))["outcome"]

    def test_cited_exact_value_passes(self):
        self.assertEqual(self.grade(), "supported")

    def test_wrong_value_fails_even_with_recognized_page(self):
        self.assertEqual(self.grade(value="GET /other"), "wrong_value")

    def test_unrelated_or_invented_evidence_fails(self):
        for quote in ("list items", "Unavailable source"):
            with self.subTest(quote=quote):
                self.assertEqual(self.grade(quote=quote), "unsupported")
        self.assertEqual(self.grade(page="unused"), "unsupported")

    def test_missing_answer_counts_as_unanswered(self):
        self.assertEqual(self.grade(value=""), "unanswered")

    def test_blocks_duplicate_portal_or_incomplete_reference(self):
        self.case["portals"][0]["expected"].pop("scope")
        with self.assertRaises(ValueError):
            validate(self.case)
        self.case["portals"][0] = self.case["portals"][1]
        with self.assertRaises(ValueError):
            validate(self.case)

    def test_model_input_excludes_oracle(self):
        self.case["portals"][0]["hidden"] = "private extra"
        payload = prompt_input(self.case, self.case["portals"][0])
        self.assertEqual(set(payload), {"tasks","pages"})
        self.assertNotIn("private extra", json.dumps(payload))
        self.assertNotIn("expected", payload)

    def test_missing_portal_or_duplicate_task_rejected(self):
        with self.assertRaises(ValueError):
            score(self.case, {})
        replies = {p["id"]: {"answers": [{"task":"scope"}] * 3} for p in self.case["portals"]}
        with self.assertRaises(ValueError):
            score(self.case, replies)

    def test_end_to_end_uses_one_independent_call_per_portal(self):
        seen = []
        def fake(provider, model, instructions, payload, schema):
            data = json.loads(payload)
            seen.append(data["pages"])
            answer = {"answers":[{"task":t["id"], "value":"", "page":"", "quote":""}
                                 for t in data["tasks"]]}
            return answer, {"model":"fixture","tool_calls":0}
        receipt = run(self.case, "codex", "fixture", fake)
        self.assertEqual(len(receipt["calls"]), 2)
        self.assertNotEqual(seen[0], seen[1])
        self.assertEqual([r["supported"] for r in receipt["scorecards"]], [0, 0])

    def test_rejects_nonzero_tool_count(self):
        def bad(*args):
            return {}, {"tool_calls":1, "model":"fixture"}
        with self.assertRaises(ValueError):
            run(self.case, "codex", None, bad)


if __name__ == "__main__":
    unittest.main()
