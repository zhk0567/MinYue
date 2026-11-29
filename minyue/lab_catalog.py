"""Build the ICH listening-lab catalog (single-instrument solo only)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from minyue.instruments import INSTRUMENT_CHOICES, INSTRUMENTS, instrument_label

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = PROJECT_ROOT / "datasets" / "ich_music" / "eval"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "output" / "generate"

# Solo / single-lead baseline samples for per-instrument judging.
# Multi-instrument tracks are listed separately as out-of-scope.
SOLO_MANIFEST: list[dict[str, str]] = [
    {
        "instrument": "guzheng",
        "eval_id": "inst_gz_solo_calm",
        "task_id": "e297996a-5435-44ea-9bdb-a17ff7c32a71",
        "note": "首轮 30s 古筝独奏",
    },
    {
        "instrument": "erhu",
        "eval_id": "inst_erhu_solo_sorrow",
        "task_id": "fb65fe5c-72a5-4b8e-a88e-c9a8de20b54e",
        "note": "二胡独奏",
    },
    {
        "instrument": "pipa",
        "eval_id": "inst_pipa_solo_martial",
        "task_id": "9c89c5ea-dbbc-464b-8401-7ed3d6ddc949",
        "note": "琵琶独奏",
    },
    {
        "instrument": "guqin",
        "eval_id": "inst_guqin_solo_ancient",
        "task_id": "41a07258-2e8a-4cbf-b402-be46fedd086c",
        "note": "古琴独奏",
    },
    {
        "instrument": "guzheng",
        "eval_id": "gf_guzheng_love",
        "task_id": "194912f3-ffd0-4244-b828-c2af9996b118",
        "note": "国风有词·古筝主导（单一乐器评判用）",
        "genre_hint": "guofeng_vocal",
    },
]

# Kept for reference only — excluded from the main solo lab list.
OUT_OF_SCOPE_MULTI: list[dict[str, str]] = [
    {
        "eval_id": "inst_dizi_xiao_duo",
        "task_id": "67cebbac-fbc9-41a5-9ba1-56754418dd32",
        "reason": "笛箫二重，非单一乐器",
    },
    {
        "eval_id": "gf_erhu_ballad",
        "task_id": "70170ba5-114b-4c30-b28a-5767649e1744",
        "reason": "二胡+古筝，非单一乐器",
    },
]


def _load_eval_prompts() -> dict[str, dict[str, Any]]:
    """Index eval prompts by id."""
    indexed: dict[str, dict[str, Any]] = {}
    for name in ("prompts_instrumental.json", "prompts_guofeng.json"):
        path = EVAL_DIR / name
        if not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        genre = data.get("genre", "")
        for item in data.get("prompts", []):
            prompt = dict(item)
            prompt["genre"] = genre
            indexed[str(prompt["id"])] = prompt
    return indexed


def _read_task_meta(output_dir: Path, task_id: str) -> dict[str, Any]:
    """Load optional task JSON sidecar."""
    path = output_dir / f"{task_id}.json"
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _audio_files_for_task(output_dir: Path, task_id: str) -> list[dict[str, Any]]:
    """List audio files belonging to a task id."""
    if not output_dir.is_dir():
        return []
    files: list[dict[str, Any]] = []
    pattern = re.compile(rf"^{re.escape(task_id)}_(\d+)\.(flac|wav|mp3)$", re.I)
    for path in sorted(output_dir.iterdir()):
        match = pattern.match(path.name)
        if not match:
            continue
        files.append(
            {
                "name": path.name,
                "url": f"/media/{path.name}",
                "index": int(match.group(1)),
                "bytes": path.stat().st_size,
            }
        )
    return files


def _is_solo_prompt(prompt: dict[str, Any], lead: str) -> bool:
    """Return True when the prompt is single-instrument solo for *lead*."""
    instruments = prompt.get("instruments") or []
    if not isinstance(instruments, list) or len(instruments) != 1:
        return False
    if str(instruments[0]).strip().lower() != lead:
        return False
    texture = str(prompt.get("texture", "solo")).strip().lower()
    return texture in {"", "solo"}


def _sample_from_row(
    row: dict[str, str],
    prompts: dict[str, dict[str, Any]],
    output_dir: Path,
) -> dict[str, Any] | None:
    """Build one solo sample dict, or None if it fails solo constraints."""
    instrument = row["instrument"]
    eval_id = row["eval_id"]
    task_id = row["task_id"]
    prompt = prompts.get(eval_id, {})
    if prompt and not _is_solo_prompt(prompt, instrument):
        # Manifest override still allowed when prompt file is multi but we
        # intentionally tagged a single-lead vocal track (guzheng love).
        if row.get("genre_hint") != "guofeng_vocal":
            return None
        instruments = prompt.get("instruments") or []
        if instruments and str(instruments[0]).lower() != instrument:
            return None

    audio_files = _audio_files_for_task(output_dir, task_id)
    return {
        "sample_key": f"{eval_id}__{task_id}",
        "eval_id": eval_id,
        "task_id": task_id,
        "instrument": instrument,
        "note": row.get("note", ""),
        "genre": prompt.get("genre") or row.get("genre_hint", "traditional_instrumental"),
        "instruments": [instrument],
        "texture": "solo",
        "mood": prompt.get("mood", ""),
        "duration": prompt.get("duration"),
        "bpm": prompt.get("bpm"),
        "key_scale": prompt.get("key_scale", ""),
        "lyrics": prompt.get("lyrics", ""),
        "audio_files": audio_files,
        "task_meta": _read_task_meta(output_dir, task_id),
        "missing_audio": len(audio_files) == 0,
    }


def build_catalog(output_dir: Path | None = None) -> dict[str, Any]:
    """Assemble instrument-centric solo listening catalog.

    Every canonical instrument appears once. Existing solo samples attach
    under that instrument; instruments without audio show empty slots.

    Args:
        output_dir: Directory containing ICH audio + task JSON.

    Returns:
        Catalog dict for the listen-only lab UI.
    """
    out = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
    prompts = _load_eval_prompts()

    samples_by_instrument: dict[str, list[dict[str, Any]]] = {
        key: [] for key in INSTRUMENT_CHOICES
    }
    for row in SOLO_MANIFEST:
        sample = _sample_from_row(row, prompts, out)
        if sample is None:
            continue
        lead = sample["instrument"]
        if lead in samples_by_instrument:
            samples_by_instrument[lead].append(sample)

    instruments: list[dict[str, Any]] = []
    for key in INSTRUMENT_CHOICES:
        meta = INSTRUMENTS[key]
        samples = samples_by_instrument[key]
        has_audio = any(not s["missing_audio"] for s in samples)
        instruments.append(
            {
                "key": key,
                "zh": meta["zh"],
                "en": meta["en"],
                "family": meta["family"],
                "label": instrument_label(key),
                "status": "ready" if has_audio else "empty",
                "status_label": "可试听" if has_audio else "暂无样例",
                "samples": samples,
                "empty": not has_audio,
            }
        )

    out_of_scope: list[dict[str, Any]] = []
    for row in OUT_OF_SCOPE_MULTI:
        out_of_scope.append(
            {
                **row,
                "audio_files": _audio_files_for_task(out, row["task_id"]),
            }
        )

    ready = sum(1 for item in instruments if item["status"] == "ready")
    return {
        "output_dir": str(out.resolve()),
        "run_label": "baseline",
        "model": "acestep-v15-turbo",
        "mode": "single_instrument_solo",
        "mode_label": "单一乐器独奏听评（同曲不混多乐器）",
        "instruments": instruments,
        "out_of_scope_multi": out_of_scope,
        "progress": {
            "instrument_total": len(instruments),
            "with_audio": ready,
            "empty": len(instruments) - ready,
        },
    }
