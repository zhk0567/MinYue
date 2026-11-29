"""Validate MinYue dataset JSON files against the local schema conventions.

PowerShell::

    cd F:\\commercial\\minyue-band
    python scripts\\validate_dataset.py --root .\\datasets\\ich_music\\seed
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from minyue.instruments import INSTRUMENTS, VALID_GENRES, VALID_TEXTURES

REQUIRED_FIELDS = ("caption", "is_instrumental", "instruments", "genre")


def validate_sample(path: Path) -> list[str]:
    """Return a list of validation errors for one sample JSON."""
    errors: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"{path}: cannot parse JSON ({exc})"]

    for field in REQUIRED_FIELDS:
        if field not in data:
            errors.append(f"{path}: missing field {field!r}")

    instruments = data.get("instruments")
    if not isinstance(instruments, list) or not instruments:
        errors.append(f"{path}: instruments must be a non-empty list")
    else:
        for key in instruments:
            if key not in INSTRUMENTS:
                errors.append(f"{path}: unknown instrument {key!r}")

    genre = data.get("genre")
    if genre not in VALID_GENRES:
        errors.append(f"{path}: invalid genre {genre!r}")

    texture = data.get("texture")
    if texture is not None and texture not in VALID_TEXTURES:
        errors.append(f"{path}: invalid texture {texture!r}")

    is_instrumental = data.get("is_instrumental")
    if genre == "traditional_instrumental" and is_instrumental is not True:
        errors.append(f"{path}: traditional_instrumental requires is_instrumental=true")
    if genre == "guofeng_vocal" and is_instrumental is not False:
        errors.append(f"{path}: guofeng_vocal requires is_instrumental=false")

    caption = data.get("caption", "")
    if isinstance(caption, str) and len(caption) < 20:
        errors.append(f"{path}: caption too short")

    lyrics_path = path.parent / f"{path.stem}.lyrics.txt"
    if not lyrics_path.is_file():
        errors.append(f"{path}: missing lyrics file {lyrics_path.name}")

    return errors


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="Validate ICH dataset metadata")
    parser.add_argument(
        "--root",
        type=str,
        default="datasets/ich_music/seed",
        help="Root directory to scan for *.json samples",
    )
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"[FAIL] Not a directory: {root}", file=sys.stderr)
        return 1

    json_files = sorted(root.rglob("*.json"))
    # Skip instruments.json / schema-like files outside seed samples
    json_files = [p for p in json_files if p.name not in {"instruments.json", "schema.json"}]

    if not json_files:
        print(f"[FAIL] No JSON samples under {root}", file=sys.stderr)
        return 1

    all_errors: list[str] = []
    for path in json_files:
        all_errors.extend(validate_sample(path))

    if all_errors:
        for err in all_errors:
            print(f"[FAIL] {err}")
        print(f"[FAIL] {len(all_errors)} issue(s) in {len(json_files)} file(s)")
        return 1

    print(f"[OK] Validated {len(json_files)} sample(s) under {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
