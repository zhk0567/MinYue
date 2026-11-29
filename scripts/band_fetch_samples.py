"""Fetch open-source Chinese instrument samples (file-by-file) for ICH Band.

Avoids huge zip downloads. Uses GitHub Contents API + raw file URLs.

PowerShell::

    cd F:\\commercial\\minyue-band
    python -u scripts\\band_fetch_samples.py
"""

from __future__ import annotations

import argparse
import base64
import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLES_DIR = PROJECT_ROOT / "band" / "samples"
MANIFEST_PATH = PROJECT_ROOT / "band" / "instruments_manifest.json"
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
UA = {"User-Agent": "MinYue-Band-Fetcher/1.0"}

# Manifest metadata written after a successful open-source fetch.
FETCH_META: dict[str, dict[str, object]] = {
    "erhu": {
        "approximate": False,
        "license": "CC0-1.0",
        "source": "sfzinstruments/aliexpress-erhu",
        "source_url": "https://github.com/sfzinstruments/aliexpress-erhu",
    },
    "guzheng": {
        "approximate": False,
        "license": "CC0-1.0",
        "source": "XSXB-Band-Samples / guzheng",
        "source_url": "https://github.com/sparklecatta-lang/XSXB-Band-Samples",
    },
    "xiao": {
        "approximate": True,
        "license": "CC0-1.0",
        "source": "XSXB-Band-Samples / xiao（recorder 整形近似）",
        "source_url": "https://github.com/sparklecatta-lang/XSXB-Band-Samples",
    },
    "suona": {
        "approximate": True,
        "license": "CC0-1.0",
        "source": "XSXB-Band-Samples / suona-oboe（oboe 整形近似）",
        "source_url": "https://github.com/sparklecatta-lang/XSXB-Band-Samples",
    },
}


def midi_to_note(midi: int) -> str:
    """Convert MIDI number to Tone.js note name."""
    return f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"


def note_name_to_midi(token: str) -> int | None:
    """Parse note tokens like A5 / F#3."""
    match = re.match(r"^([A-Ga-g])([#b]?)(-?\d+)$", token.strip())
    if not match:
        return None
    base = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[match.group(1).upper()]
    if match.group(2) == "#":
        base += 1
    elif match.group(2) == "b":
        base -= 1
    return (int(match.group(3)) + 1) * 12 + base


def _http_bytes(url: str, headers: dict[str, str] | None = None, timeout: int = 120) -> bytes:
    """GET bytes with a few retries for flaky connections."""
    merged = {**UA, **(headers or {})}
    last_err: Exception | None = None
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(url, headers=merged)
            with urllib.request.urlopen(req, timeout=timeout) as response:
                return response.read()
        except (
            urllib.error.URLError,
            TimeoutError,
            OSError,
            http.client.IncompleteRead,
            ConnectionResetError,
        ) as exc:
            last_err = exc
            print(f"[WARN] retry {attempt}/3 {exc}", flush=True)
            time.sleep(1.5 * attempt)
    assert last_err is not None
    raise last_err


def http_json(url: str) -> object:
    """GET JSON from url."""
    return json.loads(_http_bytes(url, timeout=60).decode("utf-8"))


def http_text(url: str) -> str:
    """GET text from url, with GitHub API fallback for raw LICENSE files."""
    try:
        return _http_bytes(url, timeout=60).decode("utf-8", errors="ignore")
    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
        http.client.IncompleteRead,
        ConnectionResetError,
    ):
        parsed = parse_github_raw(url)
        if parsed is None:
            raise
        owner, repo, path = parsed
        api = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}"
        data = _http_bytes(
            api,
            headers={"Accept": "application/vnd.github.raw+json"},
            timeout=60,
        )
        return data.decode("utf-8", errors="ignore")


def mirror_urls(url: str) -> list[str]:
    """Build fallback download URLs (raw + jsDelivr) for GitHub files."""
    urls = [url]
    # raw.githubusercontent.com/<owner>/<repo>/<ref>/<path>
    match = re.match(
        r"^https://raw\.githubusercontent\.com/([^/]+)/([^/]+)/([^/]+)/(.+)$",
        url,
    )
    if match:
        owner, repo, ref, path = match.groups()
        urls.append(f"https://cdn.jsdelivr.net/gh/{owner}/{repo}@{ref}/{path}")
        urls.append(f"https://fastly.jsdelivr.net/gh/{owner}/{repo}@{ref}/{path}")
    # Prefer mirrors first when raw is known flaky on some networks.
    return list(dict.fromkeys(urls[1:] + urls[:1]))


def github_api_download(owner: str, repo: str, path: str, dest: Path) -> bool:
    """Download a GitHub file via Contents API (raw media type, then base64)."""
    api = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}"
    print(f"[INFO] api-raw {api}", flush=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = _http_bytes(
            api,
            headers={"Accept": "application/vnd.github.raw+json"},
            timeout=180,
        )
        if len(data) >= 1000 and not data.lstrip().startswith(b"{"):
            dest.write_bytes(data)
            print(f"[OK] {dest.name} ({dest.stat().st_size} bytes via api-raw)", flush=True)
            return True
    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
        http.client.IncompleteRead,
        ConnectionResetError,
    ) as exc:
        print(f"[WARN] api-raw failed: {exc}", flush=True)

    print(f"[INFO] api-json {api}", flush=True)
    payload = http_json(api)
    if not isinstance(payload, dict):
        return False
    encoding = str(payload.get("encoding") or "")
    content = payload.get("content")
    if encoding != "base64" or not isinstance(content, str) or not content:
        return False
    data = base64.b64decode(content)
    if len(data) < 1000:
        return False
    dest.write_bytes(data)
    print(f"[OK] {dest.name} ({dest.stat().st_size} bytes via api-json)", flush=True)
    return True


def parse_github_raw(url: str) -> tuple[str, str, str] | None:
    """Parse owner/repo/path from a raw.githubusercontent.com URL."""
    match = re.match(
        r"^https://raw\.githubusercontent\.com/([^/]+)/([^/]+)/[^/]+/(.+)$",
        url,
    )
    if not match:
        return None
    return match.group(1), match.group(2), match.group(3)


def http_download(url: str, dest: Path) -> None:
    """Download binary url to dest if missing, trying CDN then GitHub API."""
    if dest.is_file() and dest.stat().st_size > 1000:
        print(f"[OK] exists {dest.name}", flush=True)
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []

    parsed = parse_github_raw(url)
    if parsed is not None:
        owner, repo, path = parsed
        try:
            if github_api_download(owner, repo, path, dest):
                return
            errors.append(f"api:{owner}/{repo}/{path}: no usable content")
        except (
            urllib.error.URLError,
            RuntimeError,
            TimeoutError,
            OSError,
            json.JSONDecodeError,
            http.client.IncompleteRead,
            ConnectionResetError,
        ) as exc:
            errors.append(f"api:{exc}")

    for candidate in mirror_urls(url):
        print(f"[INFO] get {candidate}", flush=True)
        try:
            data = _http_bytes(candidate, timeout=180)
            if len(data) < 1000:
                raise RuntimeError(f"too small ({len(data)} bytes)")
            dest.write_bytes(data)
            print(f"[OK] {dest.name} ({dest.stat().st_size} bytes)", flush=True)
            return
        except (
            urllib.error.URLError,
            RuntimeError,
            TimeoutError,
            OSError,
            http.client.IncompleteRead,
            ConnectionResetError,
        ) as exc:
            errors.append(f"{candidate}: {exc}")
            continue
    raise RuntimeError("all mirrors failed: " + " | ".join(errors))


def fetch_license_text(owner: str, repo: str) -> str:
    """Fetch LICENSE text, falling back to a local CC0 notice on rate limits."""
    url = f"https://raw.githubusercontent.com/{owner}/{repo}/main/LICENSE"
    try:
        return http_text(url)
    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
        http.client.IncompleteRead,
        ConnectionResetError,
    ) as exc:
        print(f"[WARN] LICENSE fetch failed ({exc}); using local CC0 notice", flush=True)
        return (
            f"CC0-1.0 (upstream: https://github.com/{owner}/{repo}). "
            "Original LICENSE could not be downloaded; verify upstream terms.\n"
        )


def write_map(instrument_id: str, urls: dict[str, str], license_text: str) -> None:
    """Write tone_map.json and LICENSE for an instrument."""
    out = SAMPLES_DIR / instrument_id
    out.mkdir(parents=True, exist_ok=True)
    (out / "LICENSE").write_text(license_text, encoding="utf-8")
    payload = {
        "instrument": instrument_id,
        "urls": urls,
        "count": len(urls),
        "preview_stub": False,
    }
    (out / "tone_map.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[OK] {instrument_id}: {len(urls)} samples mapped", flush=True)


def mark_manifest_ready(instrument_id: str) -> None:
    """Flip instrument status to ready with CC0 metadata after fetch."""
    meta = FETCH_META.get(instrument_id)
    if not meta or not MANIFEST_PATH.is_file():
        return
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    for item in data.get("instruments", []):
        if item.get("id") != instrument_id:
            continue
        item["status"] = "ready"
        item["approximate"] = bool(meta["approximate"])
        item["license"] = meta["license"]
        item["source"] = meta["source"]
        item["source_url"] = meta["source_url"]
        item["map_file"] = f"samples/{instrument_id}/tone_map.json"
        break
    MANIFEST_PATH.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"[OK] manifest marked ready: {instrument_id}", flush=True)


def thin_midis(by_midi: dict[int, str], max_samples: int) -> dict[int, str]:
    """Evenly thin pitch map to max_samples."""
    midis = sorted(by_midi)
    if len(midis) <= max_samples:
        return by_midi
    step = (len(midis) - 1) / (max_samples - 1)
    chosen = sorted({midis[int(round(i * step))] for i in range(max_samples)})
    return {m: by_midi[m] for m in chosen}


def fetch_erhu(max_samples: int) -> None:
    """Fetch AliExpress erhu sustain samples via Contents API."""
    api = "https://api.github.com/repos/sfzinstruments/aliexpress-erhu/contents/Samples/sus"
    items = http_json(api)
    assert isinstance(items, list)
    by_midi: dict[int, tuple[str, str]] = {}
    for item in items:
        name = str(item.get("name", ""))
        url = item.get("download_url")
        if not url or not name.lower().endswith(".wav"):
            continue
        if "rr1" not in name.lower():
            continue
        # erhu_a5_sus_rr1.wav / erhu_eb6_sus_rr1.wav / erhu_fs5_sus_rr1.wav
        match = re.search(r"erhu_([a-g])([sb]?)(\d+)_", name, flags=re.I)
        if not match:
            continue
        letter = match.group(1).upper()
        acc = match.group(2).lower()
        if acc == "s":
            acc = "#"
        elif acc == "b":
            acc = "b"
        else:
            acc = ""
        midi = note_name_to_midi(f"{letter}{acc}{match.group(3)}")
        if midi is None or midi in by_midi:
            continue
        by_midi[midi] = (name, str(url))

    if not by_midi:
        raise RuntimeError("No erhu rr1 sustain samples discovered")

    selected = thin_midis({m: v[0] for m, v in by_midi.items()}, max_samples)
    urls: dict[str, str] = {}
    audio_dir = SAMPLES_DIR / "erhu" / "audio"
    for midi, name in selected.items():
        _name, url = by_midi[midi]
        dest = audio_dir / _name
        http_download(url, dest)
        urls[midi_to_note(midi)] = f"/samples/erhu/audio/{_name}"

    write_map("erhu", urls, fetch_license_text("sfzinstruments", "aliexpress-erhu"))


def fetch_xsxb_from_sfz(instrument_id: str, sfz_name: str, max_samples: int) -> None:
    """Fetch XSXB-Band samples listed in an SFZ (one rr1/v1 per pitch)."""
    sfz_url = f"https://raw.githubusercontent.com/sparklecatta-lang/XSXB-Band-Samples/main/{sfz_name}"
    sfz_text = http_text(sfz_url)
    by_midi: dict[int, str] = {}
    for match in re.finditer(
        r"sample=(samples/[^\s]+)\s+pitch_keycenter=(\d+)",
        sfz_text,
    ):
        sample_rel = match.group(1)
        midi = int(match.group(2))
        # Prefer first (usually v1 rr1) for each pitch.
        if midi in by_midi:
            continue
        # Skip round-robins beyond rr1 when filename encodes them.
        if re.search(r"-rr([2-9])\.", sample_rel):
            continue
        by_midi[midi] = sample_rel

    if not by_midi:
        raise RuntimeError(f"No samples parsed from {sfz_name}")

    selected = thin_midis(by_midi, max_samples)
    urls: dict[str, str] = {}
    audio_dir = SAMPLES_DIR / instrument_id / "audio"
    for midi, rel in selected.items():
        filename = Path(rel).name
        raw = (
            "https://raw.githubusercontent.com/sparklecatta-lang/XSXB-Band-Samples/main/"
            + rel
        )
        dest = audio_dir / filename
        http_download(raw, dest)
        urls[midi_to_note(midi)] = f"/samples/{instrument_id}/audio/{filename}"

    write_map(
        instrument_id,
        urls,
        fetch_license_text("sparklecatta-lang", "XSXB-Band-Samples"),
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="Fetch ICH Band samples file-by-file")
    parser.add_argument(
        "--instruments",
        default="erhu,guzheng,xiao,suona",
        help="Comma-separated ids",
    )
    parser.add_argument("--max-samples", type=int, default=10)
    args = parser.parse_args(argv)

    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    handlers = {
        "erhu": lambda: fetch_erhu(args.max_samples),
        "guzheng": lambda: fetch_xsxb_from_sfz("guzheng", "guzheng.sfz", args.max_samples),
        "xiao": lambda: fetch_xsxb_from_sfz("xiao", "xiao.sfz", args.max_samples),
        "suona": lambda: fetch_xsxb_from_sfz("suona", "suona-oboe.sfz", args.max_samples),
    }

    for instrument_id in [p.strip() for p in args.instruments.split(",") if p.strip()]:
        if instrument_id not in handlers:
            print(f"[FAIL] unknown instrument {instrument_id}", file=sys.stderr, flush=True)
            return 1
        try:
            print(f"[INFO] fetching {instrument_id}...", flush=True)
            handlers[instrument_id]()
            mark_manifest_ready(instrument_id)
        except (urllib.error.URLError, RuntimeError, OSError, json.JSONDecodeError) as exc:
            print(f"[FAIL] {instrument_id}: {exc}", file=sys.stderr, flush=True)
            print(
                "[HINT] If network fails, run: python -u scripts\\band_make_preview_samples.py",
                file=sys.stderr,
                flush=True,
            )
            return 1

    print("[OK] done", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
