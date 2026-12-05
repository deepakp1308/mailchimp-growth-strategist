"""Transport, grounding and write-after-validation contract tests (no network)."""

import copy
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

from pm_agents import providers, runtime

SPEC = {
    "slug": "sample",
    "instructions": "Compare the evidence.",
    "fields": [
        {
            "key": "findings",
            "description": "Observed finding",
            "label": "Findings",
            "min_items": 1,
        }
    ],
}
CASE = {
    "brief": "Assess a fictional pilot.",
    "facts": {"observed": 4},
    "evidence": [{"id": "E1", "text": "Four fictional users reached first value."}],
}
RESULT = {
    "decision": "REVIEW because four users completed the task.",
    "sections": {
        "findings": [{"text": "Four users completed the task.", "evidence_ids": ["E1"]}]
    },
    "open_questions": [],
}
AUDIT = {"model": "test-model", "usage": {}, "tool_calls": 0}


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        # Domain-specific gates and artifact renderers are acceptance-tested per agent.
        self.rules = types.ModuleType("pm_agents.rules")
        self.rules.validate_facts = Mock()
        self.rules.validate_result = Mock()
        self.rules.decision_gate = Mock(return_value="REVIEW")
        renderer = types.ModuleType("pm_agents.artifacts")
        renderer.render_artifact = Mock(return_value="<p>Accepted</p>")
        self.enterContext(
            patch.dict(
                sys.modules,
                {"pm_agents.rules": self.rules, "pm_agents.artifacts": renderer},
            )
        )
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.db = root / "runs.sqlite3"
        self.enterContext(patch.object(runtime, "load_spec", return_value=SPEC))

    def test_case_validates_facts_after_shape_and_evidence(self):
        runtime.validate_case(SPEC, CASE)
        self.rules.validate_facts.assert_called_once_with(
            "sample", CASE["facts"], {"E1"}
        )
        for invalid in [
            dict(CASE, action="send"),
            dict(CASE, brief="  "),
            dict(CASE, facts=[]),
            dict(CASE, evidence=[]),
            dict(CASE, evidence=CASE["evidence"] * 2),
            dict(CASE, evidence=[{"id": "invalid id", "text": "sample"}]),
            dict(CASE, evidence=[{"id": "ok", "text": ""}]),
            dict(CASE, facts={"bad": float("nan")}),
            dict(CASE, facts={"huge": "x" * runtime.MAX_CASE_BYTES}),
        ]:
            with self.subTest(invalid=list(invalid)), self.assertRaises(ValueError):
                runtime.validate_case(SPEC, invalid)
        self.assertEqual(self.rules.validate_facts.call_count, 1)

    def test_output_rejects_invented_or_missing_evidence_duplicates_and_extra_sections(
        self,
    ):
        for sections in [
            {"findings": []},
            {"findings": [{"text": "A claim", "evidence_ids": []}]},
            {"findings": [{"text": "A claim", "evidence_ids": ["E2"]}]},
            {"findings": [{"text": "A claim", "evidence_ids": ["E1", "E1"]}]},
            {"findings": RESULT["sections"]["findings"] * 2},
            {**RESULT["sections"], "extra": []},
        ]:
            with self.subTest(sections=sections), self.assertRaises(ValueError):
                runtime.validate_output(SPEC, CASE, dict(RESULT, sections=sections))
        runtime.validate_output(SPEC, CASE, RESULT)
        self.rules.validate_result.assert_called_once()

    def test_invalid_then_valid_reply_persists_only_the_accepted_result(self):
        wrong = copy.deepcopy(RESULT)
        wrong["sections"]["findings"][0]["evidence_ids"] = ["unknown"]
        with patch.object(
            providers, "infer", side_effect=[(wrong, AUDIT), (RESULT, AUDIT)]
        ) as infer:
            rec = runtime.run("sample", CASE, db_path=self.db)
        self.assertEqual(rec["attempts"], 2)
        self.assertEqual(rec["result"], RESULT)
        self.assertIn(
            "required_decision_prefix: REVIEW", infer.call_args_list[0].args[2]
        )
        self.assertIn("Correct this issue", infer.call_args_list[1].args[2])
        self.assertEqual(len(runtime.list_runs(self.db)), 1)
        self.assertEqual(runtime.get_run(rec["id"], self.db), rec)
        self.assertIsNone(runtime.get_run("missing", self.db))

    def test_failed_validation_never_creates_a_success(self):
        self.rules.validate_result.side_effect = ValueError("Bad domain gate")
        with patch.object(providers, "infer", return_value=(RESULT, AUDIT)) as infer:
            with self.assertRaisesRegex(ValueError, "Bad domain gate"):
                runtime.run("sample", CASE, db_path=self.db)
        self.assertEqual(infer.call_count, 2)
        self.assertEqual(runtime.list_runs(self.db), [])

    def test_simultaneous_first_writers_persist_each_accepted_run(self):
        workers = 12
        start = Barrier(workers)

        def save(_):
            start.wait(timeout=10)
            return runtime.run("sample", CASE, db_path=self.db)["id"]

        with patch.object(providers, "infer", return_value=(RESULT, AUDIT)):
            with ThreadPoolExecutor(max_workers=workers) as pool:
                identifiers = set(pool.map(save, range(workers)))
        self.assertEqual(identifiers, {r["id"] for r in runtime.list_runs(self.db)})
        self.assertEqual(len(identifiers), workers)

    def test_service_error_does_not_fallback(self):
        with patch.object(
            providers, "infer", side_effect=providers.ProviderError("no key")
        ) as infer:
            with self.assertRaisesRegex(providers.ProviderError, "no key"):
                runtime.run("sample", CASE, provider="responses", db_path=self.db)
        self.assertEqual(infer.call_count, 1)
        self.assertEqual(runtime.list_runs(self.db), [])


class ProviderTests(unittest.TestCase):
    def test_codex_audit_rejects_attempted_tools_even_if_unsuccessful(self):
        events = [
            {"type": "item.started", "item": {"type": "command_execution"}},
            {"type": "turn.completed", "usage": {}},
        ]
        with self.assertRaisesRegex(providers.ProviderError, "tool"):
            providers._codex_audit("\n".join(map(json.dumps, events)))
        with self.assertRaisesRegex(providers.ProviderError, "completed turn"):
            providers._codex_audit('{"type":"thread.started"}')

    def test_codex_audit_requires_message_and_completed_turn(self):
        normal = [
            {"type": "thread.started"},
            {"type": "turn.started"},
            {"type": "item.completed", "item": {"type": "agent_message"}},
            {"type": "turn.completed", "usage": {"output_tokens": 10}},
        ]
        self.assertEqual(
            providers._codex_audit("\n".join(map(json.dumps, normal))),
            {"output_tokens": 10},
        )
        with self.assertRaises(providers.ProviderError):
            providers._codex_audit(json.dumps(normal[-1]))
        with self.assertRaises(providers.ProviderError):
            providers._codex_audit(
                "\n".join(map(json.dumps, [{"type": "tool_call.executed"}, *normal]))
            )

    def test_responses_api_sends_schema_and_instructions_and_disables_tools_and_storage(
        self,
    ):
        reply = {
            "status": "completed",
            "model": "observed",
            "id": "case-1",
            "usage": {},
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": json.dumps(RESULT)}],
                }
            ],
        }
        with patch.dict(os.environ, {"OPENAI_API_KEY": "fixture"}):
            with patch.object(
                providers.urllib.request,
                "urlopen",
                return_value=io.BytesIO(json.dumps(reply).encode()),
            ) as request:
                result, log = providers.infer(
                    "responses", "requested", "guide", "{}", {"type": "object"}
                )
        self.assertEqual(result, RESULT)
        self.assertEqual(log["model"], "observed")
        body = json.loads(request.call_args.args[0].data)
        self.assertEqual(body["tools"], [])
        self.assertIs(body["store"], False)
        self.assertTrue(body["text"]["format"]["strict"])

    def test_refusal_does_not_become_output(self):
        reply = {
            "status": "completed",
            "output": [{"type": "message", "content": [{"type": "refusal"}]}],
        }
        with patch.dict(os.environ, {"OPENAI_API_KEY": "fixture"}):
            with patch.object(
                providers.urllib.request,
                "urlopen",
                return_value=io.BytesIO(json.dumps(reply).encode()),
            ):
                with self.assertRaises(providers.ProviderError):
                    providers.infer("responses", None, "guide", "{}", {})

    def test_missing_api_key_fails_before_any_network(self):
        with (
            patch.dict(os.environ, {"OPENAI_API_KEY": ""}),
            patch.object(providers.urllib.request, "urlopen") as net,
        ):
            with self.assertRaises(providers.ProviderError):
                providers.infer("responses", None, "guide", "{}", {})
            net.assert_not_called()
