"""Runtime configuration helpers for ICH product mode."""

from __future__ import annotations

import os
from pathlib import Path

ICH_DIT_CHECKPOINT_ENV = "ICH_DIT_CHECKPOINT"
ICH_OUTPUT_DIR_ENV = "ICH_OUTPUT_DIR"
MINYUE_OUTPUT_DIR_ENV = "MINYUE_OUTPUT_DIR"
DEFAULT_ICH_OUTPUT_DIR = "output/generate"


def get_ich_dit_checkpoint() -> str | None:
    """Return the optional ICH DiT checkpoint / model id from the environment.

    When unset or empty, callers should fall back to the official base DiT.

    Returns:
        Checkpoint path or model directory name, or None.
    """
    value = os.environ.get(ICH_DIT_CHECKPOINT_ENV, "").strip()
    return value or None


def resolve_ich_output_dir(project_root: str | Path | None = None) -> Path:
    """Resolve the ICH audio output directory under the project root.

    Args:
        project_root: Optional project root. Defaults to cwd.

    Returns:
        Absolute path to the ICH output directory (not necessarily created).
    """
    override = (
        os.environ.get(MINYUE_OUTPUT_DIR_ENV, "").strip()
        or os.environ.get(ICH_OUTPUT_DIR_ENV, "").strip()
    )
    if override:
        return Path(override).expanduser().resolve()
    root = Path(project_root) if project_root else Path.cwd()
    return (root / DEFAULT_ICH_OUTPUT_DIR).resolve()
