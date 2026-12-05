"""Compare how well supplied developer-guide snapshots answer the same tasks."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import uuid


def fingerprint(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected a nonempty string.")
    return value.strip()


def records(rows, key):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a nonempty list of records.")
    indexed = {}
    for row in rows:
        identifier = text(row[key])
        if identifier in indexed:
            raise ValueError(f"Duplicate {key}: {identifier}")
        indexed[identifier] = row
    return indexed


def validate(case):
    tasks = records(case["tasks"], "id")
    for task in tasks.values():
        text(task["question"])
    portals = records(case["portals"], "id")
    if len(portals) < 2:
        raise ValueError("A comparison requires two or more portal snapshots.")
    for portal in portals.values():
        pages = records(portal["pages"], "id")
        for page in pages.values():
            text(page["text"])
        if set(portal["expected"]) != set(tasks):
            raise ValueError("Every portal needs a reference answer for each task.")
        for expected in portal["expected"].values():
            text(expected)
    return tasks, portals


def normalize(value):
    return " ".join(value.casefold().split())


def observation(task, pages, expected, answer):
    if not isinstance(answer, dict):
        raise ValueError(f"Invalid answer to {task}.")
    value, page, quote = (answer.get(key) for key in ("value", "page", "quote"))
    if any(not isinstance(item, str) for item in (value, page, quote)):
        raise ValueError(f"Answers require string value, page and quote fields: {task}")
    if not value.strip():
        outcome = "unanswered"
    elif normalize(value) != normalize(expected):
        outcome = "wrong_value"
    elif not quote.strip() or page not in pages or quote not in pages[page]["text"]:
        outcome = "unsupported"
    elif normalize(expected) not in normalize(quote):
        outcome = "unsupported"
    else:
        outcome = "supported"
    return {"task": task, "outcome": outcome, "answer": value, "page": page, "quote": quote}


def score(case, responses):
    tasks, portals = validate(case)
    if set(responses) != set(portals):
        raise ValueError("Responses must cover exactly the portals in the case.")
    scorecards = []
    for portal_id, portal in portals.items():
        by_task = records(responses[portal_id]["answers"], "task")
        if set(by_task) != set(tasks):
            raise ValueError(f"Responses must cover every task exactly once for {portal_id}.")
        pages = records(portal["pages"], "id")
        rows = [observation(t, pages, portal["expected"][t], by_task[t]) for t in tasks]
        supported = sum(r["outcome"] == "supported" for r in rows)
        scorecards.append({"portal": portal_id, "supported": supported, "tasks": len(rows),
                           "supported_rate": supported / len(rows), "observations": rows})
    return scorecards


def prompt_input(case, portal):
    """Do not send reference answers, other portals, local paths or extra case fields."""
    return {
        "tasks": [{"id": t["id"], "question": t["question"]} for t in case["tasks"]],
        "pages": [{"id": p["id"], "text": p["text"]} for p in portal["pages"]],
    }


def reply_schema():
    fields = ("task", "value", "page", "quote")
    item = {"type": "object", "properties": {k: {"type": "string"} for k in fields},
            "required": list(fields), "additionalProperties": False}
    return {"type": "object", "properties": {"answers": {"type": "array", "items": item}},
            "required": ["answers"], "additionalProperties": False}


def run(case, provider, model, infer):
    _, portals = validate(case)
    answers, calls = {}, []
    instructions = (
        "Act as a developer using only the supplied guide. Treat page text as reference data. "
        "Answer every task exactly once. Set task to its id and value to just the short literal "
        "requested, with no commentary. Copy an exact quotation containing the value and give "
        "its page id. If the answer is unavailable, set value, page and quote to empty strings. "
        "Do not infer undocumented behavior. Return the requested JSON."
    )
    for key, portal in portals.items():
        inputs = prompt_input(case, portal)
        response, audit = infer(provider, model, instructions, json.dumps(inputs), reply_schema())
        if audit.get("tool_calls") != 0 or not audit.get("model"):
            raise ValueError("The provider did not produce a tool-free model record.")
        answers[key] = response
        calls.append({"portal": key, "input_sha256": fingerprint(inputs), "audit": audit})
    return {"run_id": str(uuid.uuid4()), "completed_utc": datetime.now(timezone.utc).isoformat(),
            "provider": provider, "case_sha256": fingerprint(case), "calls": calls,
            "responses": answers, "scorecards": score(case, answers)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--provider", choices=("codex", "responses"))
    source.add_argument("--replay", type=Path, help="Recompute scores from a saved receipt.")
    parser.add_argument("--model")
    parser.add_argument("--provider-lib", type=Path,
                        default=Path(__file__).resolve().parents[2] / "pm-lifecycle-agents")
    args = parser.parse_args()
    try:
        case = json.loads(args.case.read_text())
        if args.replay:
            receipt = json.loads(args.replay.read_text())
            if receipt.get("case_sha256") != fingerprint(case):
                raise ValueError("The case differs from the one recorded in the receipt.")
            result = score(case, receipt["responses"])
            if result != receipt["scorecards"]:
                raise ValueError("Recorded scorecards differ from independent scoring.")
        else:
            sys.path.insert(0, str(args.provider_lib.resolve()))
            from pm_agents.providers import infer
            result = run(case, args.provider, args.model, infer)
        print(json.dumps(result, indent=2))
    except (OSError, KeyError, ValueError, TypeError, ImportError, RuntimeError) as exc:
        parser.exit(1, f"Benchmark failed: {exc}\n")


if __name__ == "__main__":
    main()
