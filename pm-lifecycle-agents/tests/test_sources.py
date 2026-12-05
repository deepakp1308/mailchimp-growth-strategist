import hashlib
import json
import subprocess
import unittest
from unittest.mock import patch

from pm_agents.sources import import_issue


PUBLIC = "https://github.com/Example/team-notes/issues/77"
ENTERPRISE = "https://github.intuit.com/Example/team-notes/issues/77"


class IssueImportTests(unittest.TestCase):
    def fetch(self, url=PUBLIC, **overrides):
        record = dict(
            number=77,
            html_url=url.rstrip("/"),
            state="open",
            title="Pilot feedback",
            body="One reversible pilot was requested.",
            clipped=False,
            is_pr=False,
        )
        record.update(overrides)

        def gh(args, **options):
            self.assertEqual(
                args[:6],
                [
                    "gh",
                    "api",
                    "--hostname",
                    url.split("/")[2].lower(),
                    "--method",
                    "GET",
                ],
            )
            self.assertEqual(args[-1], "repos/Example/team-notes/issues/77")
            self.assertNotIn("shell", options)
            self.assertEqual(options["stdin"], subprocess.DEVNULL)
            self.assertEqual(options["stderr"], subprocess.DEVNULL)
            self.assertGreater(options["timeout"], 0)
            options["stdout"].write(json.dumps(record).encode())

        with patch("pm_agents.sources.subprocess.run", side_effect=gh):
            return import_issue(url)

    def test_public_and_enterprise_provenance(self):
        for url in (PUBLIC, ENTERPRISE):
            with self.subTest(url=url):
                evidence = self.fetch(url)
                self.assertEqual(set(evidence), {"id", "text"})
                self.assertEqual(
                    evidence["id"],
                    "gh-" + hashlib.sha256(url.lower().encode()).hexdigest()[:16],
                )
                self.assertIn("Source: " + url, evidence["text"])
                self.assertIn("One reversible pilot", evidence["text"])
        self.assertNotEqual(self.fetch()["id"], self.fetch(ENTERPRISE)["id"])

    def test_stable_id_for_canonical_url_and_updates(self):
        self.assertEqual(
            self.fetch(PUBLIC + "/", body="", state="closed")["id"], self.fetch()["id"]
        )

    def test_omitted_content_is_labelled_and_bounded(self):
        for body, clipped in [("💡" * 3500, False), ("partial text", True)]:
            with self.subTest(clipped=clipped):
                text = self.fetch(body=body, clipped=clipped)["text"]
                self.assertLessEqual(len(text), 3500)
                self.assertTrue(text.endswith("[Issue description truncated.]"))

    def test_reject_malformed_url_before_invoking_gh(self):
        for url in [
            None,
            "http://github.com/a/b/issues/1",
            "https://gitlab.com/a/b/issues/1",
            "https://github.com.evil.invalid/a/b/issues/1",
            "https://github.com@elsewhere.invalid/a/b/issues/1",
            "https://github.com:443/a/b/issues/1",
            "https://github.com/a/../issues/1",
            "https://github.com/a/%2e%2e/issues/1",
            "https://github.com/a/b/pull/1",
            PUBLIC + "?page=2",
            PUBLIC + "#comment",
            PUBLIC + "\n",
            "https://github.com/a/b/issues/0",
        ]:
            with self.subTest(url=url), patch("pm_agents.sources.subprocess.run") as gh:
                with self.assertRaises(ValueError):
                    import_issue(url)
                gh.assert_not_called()

    def test_reject_pr_and_unexpected_issue_identity(self):
        with self.assertRaisesRegex(ValueError, "pull request"):
            self.fetch(is_pr=True)
        for changes in [
            dict(html_url=ENTERPRISE),
            dict(number=88),
            dict(title=None),
            dict(body=False),
            dict(state="pending"),
            dict(clipped="false"),
        ]:
            with self.subTest(changes=changes), self.assertRaises(RuntimeError):
                self.fetch(**changes)

    def test_bad_or_oversized_cli_response(self):
        def respond(value):
            def run(args, **options):
                options["stdout"].write(value)

            return run

        for value in [b"not json", b"[]", b" " * 64_001]:
            with (
                self.subTest(size=len(value)),
                patch("pm_agents.sources.subprocess.run", side_effect=respond(value)),
            ):
                with self.assertRaises(RuntimeError):
                    import_issue(PUBLIC)

    def test_cli_failures_have_operator_feedback(self):
        errors = [
            (FileNotFoundError(), "requires GitHub CLI"),
            (subprocess.CalledProcessError(1, "gh"), "Check gh access"),
            (subprocess.TimeoutExpired("gh", 20), "timed out"),
        ]
        for error, message in errors:
            with (
                self.subTest(error=error),
                patch("pm_agents.sources.subprocess.run", side_effect=error),
            ):
                with self.assertRaisesRegex(RuntimeError, message):
                    import_issue(PUBLIC)


if __name__ == "__main__":
    unittest.main()
