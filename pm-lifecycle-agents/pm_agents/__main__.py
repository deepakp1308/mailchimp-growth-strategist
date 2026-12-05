"""Command-line interface for the lifecycle agent suite."""

import argparse
import json
import sys
from pathlib import Path


def parser():
    root = argparse.ArgumentParser(
        description="Run and review product management agents."
    )
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="List agents and their responsibilities.")
    handoff = commands.add_parser(
        "evidence-from-run", help="Export one prior recommendation as evidence."
    )
    handoff.add_argument("id", metavar="RUN_ID")
    handoff.add_argument("--db", type=Path)
    source = commands.add_parser(
        "import-issue", help="Read a GitHub issue as one evidence record."
    )
    source.add_argument("url", metavar="URL")
    run = commands.add_parser("run", help="Run an agent against a JSON case.")
    run.add_argument("agent", metavar="SLUG")
    run.add_argument(
        "--input", required=True, metavar="FILE", help="JSON case file, or - for stdin."
    )
    run.add_argument("--provider", choices=("codex", "openai"), default="codex")
    run.add_argument(
        "--model", help="Optional model identifier for the selected provider."
    )
    run.add_argument("--db", type=Path, help="SQLite run history path.")
    run.add_argument(
        "--output", type=Path, help="Save the complete verified run as JSON."
    )
    run.add_argument("--html", type=Path, help="Save the rendered deliverable as HTML.")
    web = commands.add_parser("serve", help="Open a local HTTP workbench.")
    web.add_argument("--port", type=int, default=8765)
    web.add_argument("--db", type=Path, help="SQLite run history path.")
    return root


def main(argv=None):
    from . import runtime

    args = parser().parse_args(argv)
    try:
        if args.command == "evidence-from-run":
            from .handoff import as_evidence

            record = runtime.get_run(args.id, db_path=args.db)
            if record is None:
                raise ValueError("Run not found.")
            print(json.dumps(as_evidence(record), ensure_ascii=False, indent=2))
            return 0
        if args.command == "import-issue":
            from .sources import import_issue

            print(json.dumps(import_issue(args.url), ensure_ascii=False, indent=2))
            return 0
        if args.command == "list":
            for spec in runtime.list_specs():
                print(f"{spec['slug']}\t{spec['name']}\t{spec['summary']}")
            return 0
        if args.command == "serve":
            from .web import serve

            if not 0 <= args.port <= 65535:
                raise ValueError("Port must be between 0 and 65535.")
            serve(args.port, args.db)
            return 0
        if args.output and args.html and args.output.resolve() == args.html.resolve():
            raise ValueError("Use separate paths for the JSON and HTML outputs.")
        raw = (
            sys.stdin.read()
            if args.input == "-"
            else Path(args.input).read_text(encoding="utf-8")
        )
        record = runtime.run(
            args.agent,
            json.loads(raw),
            provider=args.provider,
            model=args.model,
            db_path=args.db,
        )
        output = json.dumps(record, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.write_text(output, encoding="utf-8")
        else:
            sys.stdout.write(output)
        if args.html:
            args.html.write_text(record["artifact"], encoding="utf-8")
        return 0
    except (KeyError, ValueError, RuntimeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
