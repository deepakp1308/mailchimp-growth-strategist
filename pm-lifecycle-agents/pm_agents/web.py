"""Loopback HTTP interface for the PM agent workbench."""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from . import runtime
from .handoff import as_evidence

ROOT = Path(__file__).resolve().parents[1]
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
MAX_REQUEST = 256 * 1024
AGENT_PATH = re.compile(
    r"/api/agents/([a-z0-9][a-z0-9_-]{0,79})/(example|verification|readme)"
)
RUN_PATH = re.compile(r"/api/runs/([A-Za-z0-9_-]{1,100})")


class WorkbenchHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port=8765, db_path=None):
        super().__init__(("127.0.0.1", port), WorkbenchHandler)
        self.db_path = db_path


class WorkbenchHandler(BaseHTTPRequestHandler):
    server_version = "PMWorkbench/1"

    def respond(self, status, value, content_type="application/json; charset=utf-8"):
        data = (
            value
            if isinstance(value, bytes)
            else json.dumps(value, ensure_ascii=False).encode()
        )
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "connect-src 'self'; frame-src 'self' about:; frame-ancestors 'none'; "
            "img-src 'self' data:; base-uri 'none'; form-action 'none'",
        )
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def error(self, status, message):
        self.respond(status, {"error": message})

    def valid_host(self):
        port = self.server.server_address[1]
        value = self.headers.get_all("Host", [])
        allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if port == 80:
            allowed.update(("localhost", "127.0.0.1"))
        if len(value) != 1 or value[0] not in allowed:
            self.error(403, "Open the workbench using its localhost address.")
            return False
        return True

    def do_GET(self):
        if not self.valid_host():
            return
        path = urlsplit(self.path).path
        try:
            if path in STATIC:
                file, content_type = STATIC[path]
                self.respond(
                    200, (ROOT / "prototype" / file).read_bytes(), content_type
                )
                return
            if path == "/api/agents":
                self.respond(200, runtime.list_specs())
                return
            if path == "/api/runs":
                self.respond(200, runtime.list_runs(db_path=self.server.db_path))
                return
            match = AGENT_PATH.fullmatch(path)
            if match:
                slug, kind = match.groups()
                if slug not in {s["slug"] for s in runtime.list_specs()}:
                    self.error(404, "Unknown agent.")
                    return
                if kind == "readme":
                    readme = ROOT / "agents" / slug / "README.md"
                    if readme.is_file():
                        self.respond(
                            200, readme.read_bytes(), "text/plain; charset=utf-8"
                        )
                    else:
                        self.error(404, "README not found.")
                    return
                file = (
                    ROOT / "agents" / slug / "example.json"
                    if kind == "example"
                    else ROOT / "verification" / f"{slug}.json"
                )
                if not file.is_file():
                    self.error(404, "No saved example is available.")
                    return
                doc = json.loads(file.read_text(encoding="utf-8"))
                if kind == "verification" and all(
                    k in doc for k in ("id", "agent", "result")
                ):
                    doc["handoff"] = as_evidence(doc)
                self.respond(200, doc)
                return
            match = RUN_PATH.fullmatch(path)
            if match:
                try:
                    record = runtime.get_run(
                        match.group(1), db_path=self.server.db_path
                    )
                except (KeyError, ValueError, FileNotFoundError):
                    record = None
                if record is None:
                    self.error(404, "Run not found.")
                else:
                    self.respond(200, dict(record, handoff=as_evidence(record)))
                return
            self.error(404, "Resource not found.")
        except Exception:
            self.error(500, "The workbench could not read the requested data.")

    def do_POST(self):
        if not self.valid_host():
            return
        if self.headers.get_all("Origin", []) != ["http://" + self.headers["Host"]]:
            self.error(
                403, "Open the workbench and submit this request from its own page."
            )
            return
        path = urlsplit(self.path).path
        if path not in ("/api/runs", "/api/import-issue"):
            self.error(404, "Resource not found.")
            return
        if self.headers.get_content_type() != "application/json":
            self.error(415, "Send JSON input.")
            return
        try:
            lengths = self.headers.get_all("Content-Length", [])
            if len(lengths) != 1 or self.headers.get("Transfer-Encoding"):
                raise ValueError
            length = int(lengths[0])
            if length < 1 or length > MAX_REQUEST:
                self.error(413, "The request must be between 1 byte and 256 KiB.")
                return
        except ValueError:
            self.error(400, "Supply one valid Content-Length header.")
            return
        try:
            self.connection.settimeout(20)
            body = json.loads(self.rfile.read(length))
            if path == "/api/import-issue":
                from .sources import import_issue

                if (
                    not isinstance(body, dict)
                    or set(body) != {"url"}
                    or not isinstance(body["url"], str)
                ):
                    raise ValueError("Supply a GitHub issue URL.")
                self.respond(200, import_issue(body["url"]))
                return
            if not isinstance(body, dict) or set(body) - {
                "agent",
                "case",
                "provider",
                "model",
            }:
                raise ValueError(
                    "Expected agent, case, provider, and optionally model."
                )
            slug = body.get("agent")
            if not isinstance(slug, str) or slug not in {
                s["slug"] for s in runtime.list_specs()
            }:
                raise ValueError("Unknown agent.")
            provider = body.get("provider", "codex")
            model = body.get("model") or None
            if provider not in ("codex", "openai"):
                raise ValueError("Select codex or openai as the provider.")
            if model is not None and (
                not isinstance(model, str)
                or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,119}", model)
            ):
                raise ValueError("Enter a valid model identifier.")
            if not isinstance(body.get("case"), dict):
                raise ValueError("Supply a case object.")
            result = runtime.run(
                slug,
                body["case"],
                provider=provider,
                model=model,
                db_path=self.server.db_path,
            )
        except (ValueError, KeyError, UnicodeError) as exc:
            self.error(400, str(exc)[:1600])
        except TimeoutError:
            self.error(408, "The request timed out.")
        except (RuntimeError, OSError) as exc:
            self.error(502, str(exc)[:1600])
        except Exception:
            self.error(500, "The agent could not complete this run.")
        else:
            self.respond(201, dict(result, handoff=as_evidence(result)))


def serve(port=8765, db_path=None):
    with WorkbenchHTTPServer(port, db_path) as server:
        print(
            f"Workbench running at http://127.0.0.1:{server.server_address[1]}",
            flush=True,
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
