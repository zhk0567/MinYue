"""Local server for MinYue Band (GarageBand-style playable instruments).

PowerShell::

    cd F:\\commercial\\minyue-band
    python scripts\\band_server.py
    # open http://127.0.0.1:8766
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
BAND_DIR = PROJECT_ROOT / "band"
SAMPLES_DIR = BAND_DIR / "samples"
MANIFEST_PATH = BAND_DIR / "instruments_manifest.json"


class MinYueBandHandler(BaseHTTPRequestHandler):
    """Serve playable-instrument UI, manifest, and local samples."""

    server_version = "MinYueBand/1.0"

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
        if content_type.startswith("audio/"):
            self.send_header("Cache-Control", "public, max-age=3600")
        else:
            self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path in {"/", "/index.html"}:
            return self._serve_file(BAND_DIR / "index.html")
        if path.startswith("/static/"):
            return self._serve_file(BAND_DIR / "static" / path[len("/static/") :])
        if path.startswith("/samples/"):
            rel = path[len("/samples/") :]
            return self._serve_file(SAMPLES_DIR / rel)
        if path in {"/instruments_manifest.json", "/api/manifest"}:
            return self._serve_file(MANIFEST_PATH)
        if path == "/api/health":
            ready = 0
            empty = 0
            if MANIFEST_PATH.is_file():
                data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
                for item in data.get("instruments", []):
                    if item.get("status") == "ready":
                        ready += 1
                    else:
                        empty += 1
            return self._send_json(
                200,
                {
                    "status": "ok",
                    "mode": "playable_instruments",
                    "ready": ready,
                    "empty": empty,
                },
            )

        self._send_json(404, {"error": f"Not found: {path}"})

    def _serve_file(self, file_path: Path) -> None:
        resolved = file_path.resolve()
        allowed_roots = (BAND_DIR.resolve(),)
        if not any(resolved == root or root in resolved.parents for root in allowed_roots):
            self._send_json(403, {"error": "Forbidden"})
            return
        if not resolved.is_file():
            self._send_json(404, {"error": f"Missing file: {file_path.as_posix()}"})
            return
        content_type = mimetypes.guess_type(str(resolved))[0] or "application/octet-stream"
        suffix = resolved.suffix.lower()
        if suffix == ".flac":
            content_type = "audio/flac"
        elif suffix == ".wav":
            content_type = "audio/wav"
        elif suffix == ".mp3":
            content_type = "audio/mpeg"
        elif suffix == ".js":
            content_type = "application/javascript; charset=utf-8"
        elif suffix == ".css":
            content_type = "text/css; charset=utf-8"
        elif suffix == ".html":
            content_type = "text/html; charset=utf-8"
        elif suffix == ".json":
            content_type = "application/json; charset=utf-8"
        self._send_bytes(200, resolved.read_bytes(), content_type)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="MinYue Band playable instruments server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args(argv)

    if not (BAND_DIR / "index.html").is_file():
        print(f"[FAIL] Missing {BAND_DIR / 'index.html'}", file=sys.stderr)
        return 1

    server = ThreadingHTTPServer((args.host, args.port), MinYueBandHandler)
    print(f"[OK] MinYue Band -> http://{args.host}:{args.port}")
    print(f"[OK] Samples: {SAMPLES_DIR}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[OK] Stopped")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
