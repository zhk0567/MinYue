"""Local web server for the MinYue single-instrument listening lab.

PowerShell::

    cd F:\\commercial\\minyue-band
    python scripts\\lab_server.py
    # open http://127.0.0.1:8765
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from minyue.lab_catalog import DEFAULT_OUTPUT_DIR, build_catalog

LAB_DIR = PROJECT_ROOT / "lab"


class MinYueLabHandler(BaseHTTPRequestHandler):
    """Serve the static listen-only lab UI and catalog API."""

    server_version = "MinYueLab/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), format % args))

    def _send_json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(self, status: int, data: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path in {"/", "/index.html"}:
            return self._serve_file(LAB_DIR / "index.html")
        if path.startswith("/static/"):
            return self._serve_file(LAB_DIR / path[len("/static/") :])
        if path.startswith("/media/"):
            name = Path(path[len("/media/") :]).name
            return self._serve_file(DEFAULT_OUTPUT_DIR / name)
        if path == "/api/catalog":
            return self._send_json(200, build_catalog(DEFAULT_OUTPUT_DIR))
        if path == "/api/health":
            return self._send_json(200, {"status": "ok", "mode": "listen_only"})

        self._send_json(404, {"error": f"Not found: {path}"})

    def do_POST(self) -> None:  # noqa: N802
        self._send_json(405, {"error": "POST not supported (listen-only lab)"})

    def _serve_file(self, file_path: Path) -> None:
        resolved = file_path.resolve()
        allowed_roots = (LAB_DIR.resolve(), DEFAULT_OUTPUT_DIR.resolve())
        if not any(
            resolved == root or root in resolved.parents for root in allowed_roots
        ):
            self._send_json(403, {"error": "Forbidden"})
            return
        if not resolved.is_file():
            self._send_json(404, {"error": f"Missing file: {file_path.name}"})
            return
        content_type = mimetypes.guess_type(str(resolved))[0] or "application/octet-stream"
        if resolved.suffix.lower() == ".flac":
            content_type = "audio/flac"
        self._send_bytes(200, resolved.read_bytes(), content_type)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="MinYue listening lab local server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)

    required_ui = ("index.html", "styles.css", "app.js")
    missing = [name for name in required_ui if not (LAB_DIR / name).is_file()]
    if missing:
        print(f"[FAIL] Lab UI missing under {LAB_DIR}: {', '.join(missing)}", file=sys.stderr)
        return 1

    # Prefer IPv4 bind; allow quick restart after agent/shell aborts.
    ThreadingHTTPServer.allow_reuse_address = True
    try:
        server = ThreadingHTTPServer((args.host, args.port), MinYueLabHandler)
    except OSError as exc:
        print(
            f"[FAIL] Cannot bind {args.host}:{args.port}: {exc}\n"
            "  Another process may hold this port (e.g. python -m http.server 8765).\n"
            "  Free it, or restart with --port <free_port>.",
            file=sys.stderr,
        )
        return 1

    print(f"[OK] MinYue Lab -> http://{args.host}:{args.port}", flush=True)
    print(f"[OK] Audio dir: {DEFAULT_OUTPUT_DIR}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[OK] Stopped", flush=True)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
