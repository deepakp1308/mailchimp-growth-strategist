"""Replay the seven published synthetic cases against today's policy, without inference."""

import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path
import unittest

from pm_agents import rules, runtime
from pm_agents.artifacts import render_artifact

ROOT = Path(__file__).resolve().parents[1]


class Anchors(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "a" and attrs.get("href", "").startswith("#"):
            self.links.add(attrs["href"][1:])


class VerifiedPilots(unittest.TestCase):
    def test_exactly_one_synthetic_acceptance_receipt_per_agent(self):
        named = {p.stem for p in (ROOT / "verification").glob("*.json")}
        self.assertEqual(named, set(rules.SLUGS))
        self.assertEqual(len(named), 7)

    def test_replay_recorded_cases_and_review_provider_evidence(self):
        for slug in rules.SLUGS:
            with self.subTest(agent=slug):
                record = json.loads(
                    (ROOT / "verification" / f"{slug}.json").read_text()
                )
                case = json.loads((ROOT / "agents" / slug / "example.json").read_text())
                self.assertEqual(record["agent"], slug)
                self.assertEqual(
                    record["case"], case, "Example changed since its verified run"
                )
                canonical = json.dumps(
                    case, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                )
                self.assertEqual(
                    record["input_sha256"],
                    hashlib.sha256(canonical.encode()).hexdigest(),
                )
                spec = runtime.load_spec(slug)
                runtime.validate_case(spec, case)
                runtime.validate_output(spec, case, record["result"])
                self.assertEqual(record["provider"], "codex")
                self.assertTrue(record["model"].startswith("gpt-"))
                self.assertIn("synthetic", record["verification_scope"].lower())
                self.assertTrue(1 <= len(record["audit"]) <= record["attempts"] <= 2)
                for audit in record["audit"]:
                    self.assertEqual(audit["tool_calls"], 0)
                    self.assertEqual(audit["model"], record["model"])
                    self.assertGreater(audit["usage"]["output_tokens"], 0)
                    self.assertRegex(audit["response_sha256"], r"^[0-9a-f]{64}$")
                for html in [
                    record["artifact"],
                    render_artifact(slug, case, record["result"]),
                ]:
                    anchors = Anchors()
                    anchors.feed(html)
                    self.assertTrue(anchors.links)
                    self.assertTrue(anchors.links <= anchors.ids)
                    self.assertTrue(
                        {f"src-{i + 1}" for i in range(len(case["evidence"]))}
                        <= anchors.ids
                    )
