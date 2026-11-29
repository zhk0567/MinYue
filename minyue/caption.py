"""Caption and API payload builders for ICH / traditional Chinese music."""

from __future__ import annotations

from typing import Any, Iterable, Sequence

from minyue.config import get_ich_dit_checkpoint
from minyue.instruments import (
    GENRE_GUOFENG,
    GENRE_TRADITIONAL,
    VALID_GENRES,
    VALID_TEXTURES,
    get_instrument,
)


def _normalize_instruments(instruments: Sequence[str]) -> list[str]:
    """Validate and deduplicate instrument keys while preserving order."""
    if not instruments:
        raise ValueError("At least one instrument is required")
    seen: set[str] = set()
    ordered: list[str] = []
    for raw in instruments:
        key = str(raw).strip().lower()
        if not key or key in seen:
            continue
        get_instrument(key)  # raises KeyError for unknown ids
        seen.add(key)
        ordered.append(key)
    if not ordered:
        raise ValueError("At least one instrument is required")
    return ordered


def _instrument_phrase(keys: Sequence[str]) -> str:
    """Format instrument names for English captions."""
    names = [str(get_instrument(k)["en"]) for k in keys]
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + f", and {names[-1]}"


def build_ich_caption(
    instruments: Sequence[str],
    *,
    genre: str = GENRE_TRADITIONAL,
    texture: str = "solo",
    mood: str = "",
    extra: str = "",
    allow_modern_drums: bool = False,
    allow_modern_bass: bool = False,
) -> str:
    """Assemble a stable English caption for ICH generation / training.

    Args:
        instruments: Canonical instrument keys (lead first).
        genre: ``traditional_instrumental`` or ``guofeng_vocal``.
        texture: ``solo``, ``duo``, or ``ensemble``.
        mood: Optional mood/scene phrase.
        extra: Optional free-form detail appended at the end.
        allow_modern_drums: If False, caption forbids modern drum kits.
        allow_modern_bass: If False, caption forbids electric/synth bass.

    Returns:
        Caption string suitable for ACE-Step ``caption`` / ``prompt``.
    """
    keys = _normalize_instruments(instruments)
    if genre not in VALID_GENRES:
        raise ValueError(f"Invalid genre: {genre!r}")
    if texture not in VALID_TEXTURES:
        raise ValueError(f"Invalid texture: {texture!r}")

    lead = get_instrument(keys[0])["en"]
    phrase = _instrument_phrase(keys)
    mood_bit = f" {mood.strip()}," if mood.strip() else ""

    if genre == GENRE_TRADITIONAL:
        caption = (
            f"A traditional Chinese instrumental piece featuring {phrase} as "
            f"the primary timbre,{mood_bit} performed as a {texture} arrangement. "
            f"Lead voice is the {lead}. Authentic acoustic Chinese traditional "
            f"instrument tone with natural room ambience; no pop vocal."
        )
    else:
        caption = (
            f"A Chinese guofeng song with clear Mandarin vocals, led by {phrase},"
            f"{mood_bit} in a {texture} traditional-instrument arrangement. "
            f"Traditional Chinese instruments dominate the mix; modern elements "
            f"remain sparse and supportive."
        )

    pollution: list[str] = []
    if not allow_modern_drums:
        pollution.append("modern drum kit")
    if not allow_modern_bass:
        pollution.append("electric or synth bass")
    if pollution:
        caption += " Avoid " + " and ".join(pollution) + "."

    if extra.strip():
        caption += " " + extra.strip().rstrip(".") + "."
    return caption


def build_ich_request_payload(
    *,
    instruments: Sequence[str],
    genre: str = GENRE_TRADITIONAL,
    texture: str = "solo",
    mood: str = "",
    extra: str = "",
    lyrics: str = "",
    duration: float = 120.0,
    bpm: float | None = None,
    key_scale: str = "",
    language: str = "zh",
    allow_modern_drums: bool = False,
    allow_modern_bass: bool = False,
    model: str | None = None,
    audio_format: str = "flac",
    batch_size: int = 1,
) -> dict[str, Any]:
    """Build a ``/release_task``-compatible payload for ICH generation.

    Args:
        instruments: Canonical instrument keys.
        genre: Target genre mode.
        texture: Arrangement texture.
        mood: Optional mood phrase.
        extra: Optional caption detail.
        lyrics: Lyrics text; ignored for pure instrumental genre.
        duration: Target duration in seconds.
        bpm: Optional BPM.
        key_scale: Optional key/scale string.
        language: Vocal language code.
        allow_modern_drums: Caption pollution flag.
        allow_modern_bass: Caption pollution flag.
        model: Optional DiT checkpoint / model id override.
        audio_format: Output audio format (``flac``/``wav`` avoid ffmpeg).
        batch_size: Number of variants to generate (1 is safer on 8GB GPUs).

    Returns:
        Dict ready to POST to the ACE-Step release_task API.
    """
    instrumental = genre == GENRE_TRADITIONAL
    caption = build_ich_caption(
        instruments,
        genre=genre,
        texture=texture,
        mood=mood,
        extra=extra,
        allow_modern_drums=allow_modern_drums,
        allow_modern_bass=allow_modern_bass,
    )
    resolved_lyrics = "[Instrumental]" if instrumental else (lyrics or "")
    payload: dict[str, Any] = {
        "prompt": caption,
        "lyrics": resolved_lyrics,
        "instrumental": instrumental,
        "vocal_language": "unknown" if instrumental else language,
        "duration": duration,
        "task_type": "text2music",
        "instruments": list(_normalize_instruments(instruments)),
        "genre": genre,
        "audio_format": audio_format,
        "batch_size": max(1, int(batch_size)),
    }
    if bpm is not None:
        payload["bpm"] = bpm
    if key_scale:
        payload["key_scale"] = key_scale

    dit = model if model else get_ich_dit_checkpoint()
    if dit:
        payload["model"] = dit
    return payload


def format_instruments_for_metadata(instruments: Iterable[str]) -> list[str]:
    """Return normalized instrument keys for dataset JSON metadata."""
    return _normalize_instruments(list(instruments))
