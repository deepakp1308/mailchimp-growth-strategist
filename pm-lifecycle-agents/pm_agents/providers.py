"""OpenAI inference transports. Neither transport executes model-proposed actions."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path


class ProviderError(RuntimeError):
    """The inference service failed, timed out, refused, or requested tools."""


class InvalidReply(ValueError):
    """The provider completed but returned a malformed result."""


def decode_reply(text: str) -> dict:
    try:
        value = json.loads(text)
    except (TypeError, json.JSONDecodeError) as exc:
        raise InvalidReply("The model returned invalid JSON.") from exc
    if not isinstance(value, dict):
        raise InvalidReply("The model must return one JSON object.")
    return value


def _codex_audit(stream: str) -> dict:
    """Require a completed turn and reject every non-message item, including failed calls."""
    completed = False
    usage = {}
    final_message = False
    for line in stream.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ProviderError("Codex returned an unreadable audit event.") from exc
        if not isinstance(event, dict):
            raise ProviderError("Codex returned an unexpected audit event.")
        kind = event.get("type", "")
        if kind in {"item.started", "item.updated", "item.completed"}:
            item_type = event.get("item", {}).get("type")
            if kind == "item.completed" and item_type == "agent_message":
                final_message = True
            if item_type not in {"agent_message", "reasoning"}:
                raise ProviderError(
                    "Codex attempted a tool or an unrecognized item. Run discarded."
                )
        elif kind == "turn.completed":
            completed = True
            usage = event.get("usage") or {}
        elif kind in {"turn.failed", "error"}:
            raise ProviderError("Codex reported an unsuccessful turn.")
        elif kind not in {"thread.started", "turn.started", "warning"}:
            raise ProviderError(
                "Codex returned an unrecognized audit event. Run discarded."
            )
    if not completed or not final_message:
        raise ProviderError(
            "Codex did not record a completed turn with a final agent message."
        )
    return usage


def _codex(instructions: str, data: str, schema: dict, model: str):
    with tempfile.TemporaryDirectory(prefix="pm-agent-") as temp:
        base = Path(temp)
        work = base / "empty"
        work.mkdir()
        final = base / "result.json"
        schema_file = base / "schema.json"
        schema_file.write_text(json.dumps(schema), encoding="utf-8")
        args = [
            "codex",
            "exec",
            "--ignore-user-config",
            "--ephemeral",
            "--skip-git-repo-check",
            "--sandbox",
            "read-only",
            "-c",
            'web_search="disabled"',
            "-c",
            "features.shell_tool=false",
            "-c",
            "features.unified_exec=false",
            "-c",
            "features.apps=false",
            "-c",
            "features.plugins=false",
            "-c",
            "features.multi_agent=false",
            "-c",
            "features.multi_agent_v2=false",
            "--model",
            model,
            "--cd",
            str(work),
            "--json",
            "--output-schema",
            str(schema_file),
            "--output-last-message",
            str(final),
            "-",
        ]
        try:
            proc = subprocess.run(
                args,
                input=instructions + "\n\nCase data (JSON)\n" + data,
                cwd=work,
                capture_output=True,
                text=True,
                timeout=240,
                check=False,
            )
        except FileNotFoundError as exc:
            raise ProviderError(
                "Codex CLI unavailable. Install Codex and sign in, or select the API provider."
            ) from exc
        except subprocess.TimeoutExpired as exc:
            raise ProviderError("Codex timed out after 240 seconds.") from exc
        if proc.returncode:
            # Raw CLI output may contain user data. Report only the failure category.
            diagnostic = (proc.stderr + proc.stdout).lower()
            if (
                "401" in diagnostic
                or "unauthorized" in diagnostic
                or "not logged in" in diagnostic
            ):
                detail = "Check the local Codex sign-in."
            elif "unsupported" in diagnostic or "invalid schema" in diagnostic:
                detail = "Check that the selected model supports the requested output schema."
            else:
                detail = "Check CLI availability, sign-in, model access and network connectivity."
            raise ProviderError(f"Codex exited with code {proc.returncode}. {detail}")
        usage = _codex_audit(proc.stdout)
        if not final.is_file():
            raise InvalidReply("Codex completed without a final JSON message.")
        text = final.read_text(encoding="utf-8")
        return decode_reply(text), {
            "model": model,
            "usage": usage,
            "tool_calls": 0,
            "response_sha256": hashlib.sha256(text.encode()).hexdigest(),
        }


def _responses(instructions: str, data: str, schema: dict, model: str):
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise ProviderError("The OpenAI Responses API requires OPENAI_API_KEY.")
    body = {
        "model": model,
        "instructions": instructions,
        "input": data,
        "store": False,
        "tools": [],
        "max_output_tokens": 12000,
        "text": {
            "format": {
                "type": "json_schema",
                "name": "pm_decision",
                "strict": True,
                "schema": schema,
            }
        },
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/responses",
        method="POST",
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        data=json.dumps(body).encode(),
    )
    try:
        with urllib.request.urlopen(req, timeout=240) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as exc:
        raise ProviderError(
            f"OpenAI Responses API returned HTTP {exc.code}. Check model access, quota and API credentials."
        ) from exc
    except (OSError, ValueError) as exc:
        raise ProviderError(
            "Could not obtain a valid response from the OpenAI API."
        ) from exc
    if not isinstance(reply, dict) or reply.get("status") != "completed":
        raise ProviderError("OpenAI returned an incomplete or unsuccessful response.")
    parts = []
    for item in reply.get("output", []):
        if item.get("type") == "reasoning":
            continue
        if item.get("type") != "message":
            raise ProviderError("OpenAI returned an unexpected non-message item.")
        for part in item.get("content", []):
            if part.get("type") != "output_text":
                raise ProviderError(
                    "OpenAI declined or did not return structured output."
                )
            parts.append(part["text"])
    text = "".join(parts)
    return decode_reply(text), {
        "model": reply.get("model", model),
        "usage": reply.get("usage", {}),
        "tool_calls": 0,
        "response_id": reply.get("id"),
        "response_sha256": hashlib.sha256(text.encode()).hexdigest(),
    }


def infer(provider: str, model: str | None, instructions: str, data: str, schema: dict):
    if provider == "codex":
        return _codex(
            instructions,
            data,
            schema,
            model or os.getenv("PM_CODEX_MODEL") or "gpt-6-sol",
        )
    if provider in {"responses", "openai"}:
        return _responses(
            instructions,
            data,
            schema,
            model or os.getenv("PM_OPENAI_MODEL") or "gpt-4.1",
        )
    raise ValueError("Unknown provider. Choose codex or responses.")
