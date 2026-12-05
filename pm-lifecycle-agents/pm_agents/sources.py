"""Read the title, state, and description of an explicitly selected GitHub issue."""

import hashlib
import json
import os
import re
import subprocess
import tempfile


_ISSUE_URL = re.compile(
    r"https://(?P<host>github\.com|github\.intuit\.com)"
    r"/(?P<owner>[A-Za-z0-9][A-Za-z0-9_-]{0,38})"
    r"/(?P<repo>[A-Za-z0-9._-]{1,100})/issues/(?P<number>[1-9][0-9]{0,9})/?",
    re.ASCII | re.IGNORECASE,
)
_FIELDS = (
    '{number,html_url,state,title:(.title[:300]),body:((.body // "")[:3500]),'
    'clipped:((.body // "") | length > 3500),is_pr:has("pull_request")}'
)
_MAX_TEXT = 3500
_TRUNCATED = "\n[Issue description truncated.]"


def import_issue(url: str) -> dict[str, str]:
    """Import one issue through the selected host's existing gh authentication.

    The issue body is input evidence. Importing does not post a comment,
    update the issue, write a local record, or invoke a model.
    """
    match = _ISSUE_URL.fullmatch(url) if isinstance(url, str) else None
    if not match or match["repo"] in (".", ".."):
        raise ValueError(
            "Provide an HTTPS issue URL on github.com or github.intuit.com."
        )
    host = match["host"].lower()
    owner, repo, number = match["owner"], match["repo"], match["number"]
    canonical = f"https://{host}/{owner}/{repo}/issues/{number}"
    endpoint = f"repos/{owner}/{repo}/issues/{number}"
    args = [
        "gh",
        "api",
        "--hostname",
        host,
        "--method",
        "GET",
        "--jq",
        _FIELDS,
        endpoint,
    ]
    env = {**os.environ, "GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1"}
    env.pop("GH_DEBUG", None)
    try:
        # Project only the required metadata and text before it crosses the CLI boundary.
        # Use a temporary stream so a broken client cannot allocate unbounded Python RAM.
        with tempfile.TemporaryFile() as stream:
            subprocess.run(
                args,
                stdout=stream,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                env=env,
                timeout=20,
                check=True,
            )
            stream.seek(0)
            raw = stream.read(64_001)
    except FileNotFoundError as exc:
        raise RuntimeError("Issue import requires GitHub CLI (gh) on PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            f"The read from {host} timed out. Retry the issue import."
        ) from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            f"Could not read this issue. Check gh access to {host} and the issue URL."
        ) from exc
    if len(raw) > 64_000:
        raise RuntimeError("GitHub CLI returned more issue data than expected.")
    try:
        data = json.loads(raw)
    except (UnicodeError, ValueError) as exc:
        raise RuntimeError("GitHub CLI returned invalid issue data.") from exc
    if not isinstance(data, dict):
        raise RuntimeError("GitHub CLI returned invalid issue metadata.")
    if data.get("is_pr") is True:
        raise ValueError("This URL identifies a pull request. Select a GitHub issue.")
    if (
        data.get("is_pr") is not False
        or type(data.get("number")) is not int
        or data["number"] != int(number)
        or data.get("state") not in ("open", "closed")
        or not isinstance(data.get("title"), str)
        or not data["title"].strip()
        or not isinstance(data.get("body"), str)
        or type(data.get("clipped")) is not bool
        or not isinstance(data.get("html_url"), str)
        or data["html_url"].lower() != canonical.lower()
    ):
        raise RuntimeError(
            "GitHub returned unexpected issue metadata. Check the current issue URL."
        )
    source = data["html_url"]
    prefix = (
        f"Source: {source}\nTitle: {data['title'][:300]}\nState: {data['state']}\n\n"
    )
    body = data["body"]
    if data["clipped"] or len(prefix) + len(body) > _MAX_TEXT:
        body = body[: _MAX_TEXT - len(prefix) - len(_TRUNCATED)] + _TRUNCATED
    source_id = "gh-" + hashlib.sha256(source.lower().encode()).hexdigest()[:16]
    return {"id": source_id, "text": prefix + body}
