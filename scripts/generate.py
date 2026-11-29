"""MinYue text-to-music CLI (ACE-Step API client).

Builds domain captions from the instrument vocabulary and submits a
``/release_task`` job to a running ACE-Step API server. Downloads audio
into ``output/generate/`` (or ``ICH_OUTPUT_DIR`` / ``MINYUE_OUTPUT_DIR``).

Examples (PowerShell)::

    cd F:\\commercial\\minyue-band
    python scripts/generate.py --instruments guzheng --genre traditional_instrumental
    python scripts/generate.py --instruments erhu,guzheng --genre guofeng_vocal --lyrics-file .\\lyrics.txt
    python scripts/generate.py --eval-id inst_gz_solo_calm --dry-run
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from minyue.caption import build_ich_request_payload
from minyue.config import get_ich_dit_checkpoint, resolve_ich_output_dir
from minyue.instruments import GENRE_GUOFENG, GENRE_TRADITIONAL, INSTRUMENT_CHOICES

DEFAULT_API_URL = "http://127.0.0.1:8001"
EVAL_DIR = PROJECT_ROOT / "datasets" / "ich_music" / "eval"


def _parse_instruments(raw: str) -> list[str]:
    """Split a comma-separated instrument list."""
    return [part.strip() for part in raw.split(",") if part.strip()]


def _load_eval_prompt(eval_id: str) -> dict[str, Any]:
    """Load a fixed eval prompt by id from datasets/ich_music/eval."""
    for name in ("prompts_instrumental.json", "prompts_guofeng.json"):
        path = EVAL_DIR / name
        data = json.loads(path.read_text(encoding="utf-8"))
        for item in data.get("prompts", []):
            if item.get("id") == eval_id:
                item = dict(item)
                item["genre"] = data.get("genre", GENRE_TRADITIONAL)
                return item
    raise SystemExit(f"Unknown eval id: {eval_id}")


def _unwrap_api_payload(parsed: Any) -> Any:
    """Unwrap ACE-Step ``{data, code, error}`` envelopes when present."""
    if not isinstance(parsed, dict):
        return parsed
    if "data" in parsed:
        return parsed["data"]
    return parsed


def _http_json(
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
    timeout: float = 60.0,
) -> Any:
    """Send a JSON HTTP request and return the parsed object."""
    body = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.URLError as exc:
        raise SystemExit(f"API request failed: {exc}") from exc
    if not raw:
        return {}
    parsed = json.loads(raw)
    if isinstance(parsed, dict) and parsed.get("error"):
        raise SystemExit(f"API error: {parsed['error']}")
    return _unwrap_api_payload(parsed)


def _download(url: str, dest: Path) -> None:
    """Download a binary URL to dest."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=120) as response:
        dest.write_bytes(response.read())


def _normalize_task_status(raw_status: Any) -> str:
    """Map API status codes/strings to a coarse status label."""
    if raw_status is None:
        return "unknown"
    if isinstance(raw_status, int):
        return {0: "running", 1: "done", 2: "failed"}.get(raw_status, str(raw_status))
    text = str(raw_status).strip().lower()
    if text in {"0", "pending", "queued", "running", "processing"}:
        return "running"
    if text in {"1", "done", "success", "completed", "finished"}:
        return "done"
    if text in {"2", "failed", "error"}:
        return "failed"
    return text


def _extract_result_items(task_payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Parse the nested ``result`` field from a query_result task object."""
    items = task_payload.get("result")
    if isinstance(items, str):
        try:
            items = json.loads(items)
        except json.JSONDecodeError:
            items = []
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, dict)]


def _poll_and_save(
    api_url: str,
    task_id: str,
    output_dir: Path,
    poll_seconds: float = 2.0,
    timeout_seconds: float = 600.0,
) -> list[Path]:
    """Poll query_result until done and download audio files."""
    deadline = time.time() + timeout_seconds
    saved: list[Path] = []
    while time.time() < deadline:
        # API docs: POST /query_result with task_id_list.
        raw = _http_json(
            "POST",
            f"{api_url.rstrip('/')}/query_result",
            {"task_id_list": [task_id]},
        )
        # Envelope unwrap may return a list directly for query_result.
        if isinstance(raw, list):
            task_list = raw
        elif isinstance(raw, dict):
            maybe = raw.get("data", raw)
            task_list = maybe if isinstance(maybe, list) else [raw]
        else:
            task_list = []

        task_payload = next(
            (
                item
                for item in task_list
                if isinstance(item, dict) and str(item.get("task_id", "")) == task_id
            ),
            task_list[0] if task_list and isinstance(task_list[0], dict) else {},
        )
        status = _normalize_task_status(task_payload.get("status"))
        if status == "running":
            time.sleep(poll_seconds)
            continue
        if status == "failed":
            raise SystemExit(f"Generation failed: {task_payload}")

        items = _extract_result_items(task_payload)
        # Some servers keep status numeric only inside nested result rows.
        if not items and status not in {"done"}:
            time.sleep(poll_seconds)
            continue

        meta_path = output_dir / f"{task_id}.json"
        meta_path.write_text(
            json.dumps(task_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        for index, item in enumerate(items, start=1):
            file_url = item.get("file") or item.get("url") or ""
            if not file_url:
                continue
            if file_url.startswith("/"):
                file_url = f"{api_url.rstrip('/')}{file_url}"
            suffix = Path(urllib.parse.urlparse(file_url).path).suffix or ".flac"
            dest = output_dir / f"{task_id}_{index}{suffix}"
            _download(file_url, dest)
            saved.append(dest)
        return saved
    raise SystemExit(f"Timed out waiting for task {task_id}")


def build_arg_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Generate ICH / Chinese traditional music via ACE-Step API",
    )
    parser.add_argument(
        "--instruments",
        type=str,
        default="",
        help=f"Comma-separated keys: {', '.join(INSTRUMENT_CHOICES)}",
    )
    parser.add_argument(
        "--genre",
        choices=[GENRE_TRADITIONAL, GENRE_GUOFENG],
        default=GENRE_TRADITIONAL,
    )
    parser.add_argument("--texture", choices=["solo", "duo", "ensemble"], default="solo")
    parser.add_argument("--mood", type=str, default="")
    parser.add_argument("--extra", type=str, default="")
    parser.add_argument("--lyrics", type=str, default="")
    parser.add_argument("--lyrics-file", type=str, default="")
    parser.add_argument("--duration", type=float, default=120.0)
    parser.add_argument("--bpm", type=float, default=None)
    parser.add_argument("--key-scale", type=str, default="")
    parser.add_argument("--api-url", type=str, default=os.environ.get("ACESTEP_API_URL", DEFAULT_API_URL))
    parser.add_argument("--model", type=str, default="", help="Override DiT model / ICH checkpoint")
    parser.add_argument(
        "--audio-format",
        type=str,
        default="flac",
        choices=["flac", "wav", "mp3"],
        help="Output format (flac/wav do not require ffmpeg)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=1,
        help="Variants per request (default 1 for low-VRAM GPUs)",
    )
    parser.add_argument("--eval-id", type=str, default="", help="Use a fixed eval prompt id")
    parser.add_argument("--dry-run", action="store_true", help="Print payload only")
    parser.add_argument("--list-instruments", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.list_instruments:
        for key in INSTRUMENT_CHOICES:
            print(key)
        return 0

    lyrics = args.lyrics
    if args.lyrics_file:
        lyrics = Path(args.lyrics_file).read_text(encoding="utf-8")

    if args.eval_id:
        prompt = _load_eval_prompt(args.eval_id)
        instruments = prompt["instruments"]
        genre = prompt["genre"]
        texture = prompt.get("texture", "solo")
        mood = prompt.get("mood", "")
        duration = float(prompt.get("duration", 120))
        bpm = prompt.get("bpm")
        key_scale = prompt.get("key_scale", "")
        lyrics = prompt.get("lyrics", lyrics)
    else:
        if not args.instruments:
            parser.error("--instruments is required unless --eval-id or --list-instruments")
        instruments = _parse_instruments(args.instruments)
        genre = args.genre
        texture = args.texture
        mood = args.mood
        duration = args.duration
        bpm = args.bpm
        key_scale = args.key_scale

    model = args.model or get_ich_dit_checkpoint()
    payload = build_ich_request_payload(
        instruments=instruments,
        genre=genre,
        texture=texture,
        mood=mood,
        extra=args.extra,
        lyrics=lyrics,
        duration=duration,
        bpm=bpm,
        key_scale=key_scale,
        model=model,
        audio_format=args.audio_format,
        batch_size=args.batch_size,
    )

    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if args.dry_run:
        return 0

    api_url = args.api_url.rstrip("/")
    health = _http_json("GET", f"{api_url}/health")
    if not health and health != {}:
        print(f"[WARN] Unexpected health payload: {health}", file=sys.stderr)

    submit = _http_json("POST", f"{api_url}/release_task", payload)
    task_id = str(submit.get("task_id") or submit.get("id") or "")
    if not task_id:
        raise SystemExit(f"No task_id in response: {submit}")
    print(f"[OK] task_id={task_id}")

    output_dir = resolve_ich_output_dir(PROJECT_ROOT)
    output_dir.mkdir(parents=True, exist_ok=True)
    saved = _poll_and_save(api_url, task_id, output_dir)
    for path in saved:
        print(f"[OK] saved {path}")
    if not saved:
        print(f"[WARN] No audio files downloaded; see {output_dir / (task_id + '.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
