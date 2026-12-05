import contextlib
import io
import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from pm_agents import runtime, web
from pm_agents.__main__ import main
from pm_agents.handoff import as_evidence

SLUG = "test-agent"
CASE = {
    "brief": "Review the decision.",
    "evidence": [{"id": "S1", "text": "Input"}],
    "facts": {},
}
SPEC = {"slug": SLUG, "name": "Test agent", "summary": "Test case.", "fields": []}
RECORD = {
    "id": "ab123",
    "agent": SLUG,
    "result": {
        "decision": "Review",
        "sections": {"actions": [{"text": "Request a review", "evidence_ids": ["S1"]}]},
        "open_questions": [],
    },
    "artifact": "<p>Review</p>",
    "case": CASE,
}


class LocalAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = web.WorkbenchHTTPServer(0)
        cls.host, cls.port = cls.server.server_address
        cls.origin = f"http://{cls.host}:{cls.port}"
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join()

    def request(self, path, method="GET", body=None, headers=None):
        conn = HTTPConnection(self.host, self.port, timeout=8)
        try:
            conn.request(method, path, body, headers or {})
            response = conn.getresponse()
            return (
                response.status,
                response.read(),
                response.getheader("Content-Security-Policy"),
            )
        finally:
            conn.close()

    def test_initial_page_and_static_restrictions(self):
        status, page, policy = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn(b'aria-label="Lifecycle agents"', page)
        self.assertIn("frame-ancestors 'none'", policy)
        self.assertEqual(self.request("/../pm_agents/web.py")[0], 404)

    def test_foreign_host_rejected(self):
        self.assertEqual(
            self.request("/api/agents", headers={"Host": "outside.invalid"})[0], 403
        )

    def test_mutations_accept_only_same_origin_json(self):
        url = "/api/runs"
        for origin in ("https://outside.invalid", "", self.origin + "/"):
            self.assertEqual(
                self.request(url, "POST", "{}", {"Origin": origin})[0], 403
            )
        self.assertEqual(
            self.request(url, "POST", "{}", {"Origin": self.origin})[0], 415
        )
        headers = {"Origin": self.origin, "Content-Type": "application/json"}
        self.assertEqual(
            self.request(url, "POST", b"x" * (web.MAX_REQUEST + 1), headers)[0], 413
        )
        self.assertEqual(self.request(url, "POST", b"not-json", headers)[0], 400)

    def test_run_roundtrip_with_test_double(self):
        with (
            patch.object(runtime, "list_specs", return_value=[SPEC]),
            patch.object(runtime, "run", return_value=RECORD) as invoke,
        ):
            status, data, _ = self.request(
                "/api/runs",
                "POST",
                json.dumps({"agent": SLUG, "case": CASE}),
                {"Origin": self.origin, "Content-Type": "application/json"},
            )
        self.assertEqual(status, 201)
        invoke.assert_called_once_with(
            SLUG, CASE, provider="codex", model=None, db_path=None
        )
        self.assertEqual(json.loads(data)["handoff"]["id"], "run-ab123")
        with patch.object(runtime, "get_run", return_value=None):
            self.assertEqual(self.request("/api/runs/missing")[0], 404)
        with patch.object(runtime, "get_run", return_value=RECORD):
            self.assertIn(
                "S1", json.loads(self.request("/api/runs/ab123")[1])["handoff"]["text"]
            )

    def test_issue_import_adds_evidence_without_running_a_model(self):
        from pm_agents import sources

        record = CASE["evidence"][0]
        with (
            patch.object(sources, "import_issue", return_value=record) as fetch,
            patch.object(runtime, "run") as run,
        ):
            status, data, _ = self.request(
                "/api/import-issue",
                "POST",
                '{"url":"https://github.com/o/r/issues/9"}',
                {"Origin": self.origin, "Content-Type": "application/json"},
            )
        self.assertEqual((status, json.loads(data)), (200, record))
        fetch.assert_called_once_with("https://github.com/o/r/issues/9")
        run.assert_not_called()

    def test_readme_and_published_example(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            agentdir = root / "agents" / SLUG
            agentdir.mkdir(parents=True)
            (agentdir / "README.md").write_text("# Guide", encoding="utf-8")
            (agentdir / "example.json").write_text(json.dumps(CASE), encoding="utf-8")
            (root / "verification").mkdir()
            (root / "verification" / f"{SLUG}.json").write_text(
                json.dumps(RECORD), encoding="utf-8"
            )
            with (
                patch.object(web, "ROOT", root),
                patch.object(runtime, "list_specs", return_value=[SPEC]),
            ):
                self.assertEqual(
                    self.request(f"/api/agents/{SLUG}/readme")[:2], (200, b"# Guide")
                )
                self.assertEqual(
                    json.loads(self.request(f"/api/agents/{SLUG}/example")[1]), CASE
                )
                doc = json.loads(self.request(f"/api/agents/{SLUG}/verification")[1])
                self.assertEqual(doc["handoff"], as_evidence(RECORD))
                self.assertEqual(self.request("/api/agents/unknown/readme")[0], 404)


class CLITests(unittest.TestCase):
    def test_writes_json_and_html_separately(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output, html = [
                root / n for n in ["in.json", "out.json", "view.html"]
            ]
            source.write_text(json.dumps(CASE), encoding="utf-8")
            with patch.object(runtime, "run", return_value=RECORD) as run:
                self.assertEqual(
                    main(
                        [
                            "run",
                            SLUG,
                            "--input",
                            str(source),
                            "--output",
                            str(output),
                            "--html",
                            str(html),
                        ]
                    ),
                    0,
                )
                run.assert_called_once_with(
                    SLUG, CASE, provider="codex", model=None, db_path=None
                )
            self.assertEqual(json.loads(output.read_text()), RECORD)
            self.assertEqual(html.read_text(), RECORD["artifact"])

    def test_cli_list_and_handoff(self):
        output = io.StringIO()
        with (
            contextlib.redirect_stdout(output),
            patch.object(runtime, "list_specs", return_value=[SPEC]),
        ):
            self.assertEqual(main(["list"]), 0)
        self.assertIn("Test agent", output.getvalue())
        output = io.StringIO()
        with (
            contextlib.redirect_stdout(output),
            patch.object(runtime, "get_run", return_value=RECORD),
        ):
            self.assertEqual(main(["evidence-from-run", "ab123"]), 0)
        result = json.loads(output.getvalue())
        self.assertIn("Prior agent recommendation", result["text"])
        self.assertIn("S1", result["text"])
        self.assertIn(RECORD["id"], result["text"])

    def test_input_errors_exit_nonzero(self):
        with (
            patch("sys.stdin", io.StringIO("}")),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(main(["run", SLUG, "--input", "-"]), 1)


if __name__ == "__main__":
    unittest.main()
