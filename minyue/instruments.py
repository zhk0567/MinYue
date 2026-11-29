"""Canonical Chinese traditional instrument vocabulary for ICH captions."""

from __future__ import annotations

from typing import Any

# Stable prompt tokens (English/pinyin) used in training captions and product UI.
INSTRUMENTS: dict[str, dict[str, Any]] = {
    "guzheng": {
        "zh": "古筝",
        "en": "guzheng",
        "family": "plucked",
        "aliases": ["zheng", "Chinese zither"],
    },
    "guqin": {
        "zh": "古琴",
        "en": "guqin",
        "family": "plucked",
        "aliases": ["qin"],
    },
    "pipa": {
        "zh": "琵琶",
        "en": "pipa",
        "family": "plucked",
        "aliases": ["Chinese lute"],
    },
    "erhu": {
        "zh": "二胡",
        "en": "erhu",
        "family": "bowed",
        "aliases": ["Chinese two-string fiddle"],
    },
    "dizi": {
        "zh": "笛子",
        "en": "dizi",
        "family": "wind",
        "aliases": ["bamboo flute", "di"],
    },
    "xiao": {
        "zh": "箫",
        "en": "xiao",
        "family": "wind",
        "aliases": ["vertical bamboo flute"],
    },
    "sheng": {
        "zh": "笙",
        "en": "sheng",
        "family": "wind",
        "aliases": ["mouth organ"],
    },
    "suona": {
        "zh": "唢呐",
        "en": "suona",
        "family": "wind",
        "aliases": ["Chinese shawm"],
    },
    "yangqin": {
        "zh": "扬琴",
        "en": "yangqin",
        "family": "struck",
        "aliases": ["Chinese hammered dulcimer"],
    },
    "ruan": {
        "zh": "阮",
        "en": "ruan",
        "family": "plucked",
        "aliases": ["moon lute"],
    },
    "liuqin": {
        "zh": "柳琴",
        "en": "liuqin",
        "family": "plucked",
        "aliases": [],
    },
    "zhongruan": {
        "zh": "中阮",
        "en": "zhongruan",
        "family": "plucked",
        "aliases": [],
    },
    "konghou": {
        "zh": "箜篌",
        "en": "konghou",
        "family": "plucked",
        "aliases": ["Chinese harp"],
    },
    "bianzhong": {
        "zh": "编钟",
        "en": "bianzhong",
        "family": "percussion",
        "aliases": ["bronze bells"],
    },
    "drum_chinese": {
        "zh": "中国鼓",
        "en": "Chinese drum",
        "family": "percussion",
        "aliases": ["tanggu", "dagu"],
    },
}

INSTRUMENT_CHOICES: list[str] = sorted(INSTRUMENTS.keys())

GENRE_TRADITIONAL = "traditional_instrumental"
GENRE_GUOFENG = "guofeng_vocal"
VALID_GENRES: frozenset[str] = frozenset({GENRE_TRADITIONAL, GENRE_GUOFENG})
VALID_TEXTURES: frozenset[str] = frozenset({"solo", "duo", "ensemble"})


def get_instrument(key: str) -> dict[str, Any]:
    """Return instrument metadata for a canonical key.

    Args:
        key: Canonical instrument id (e.g. ``guzheng``).

    Returns:
        Instrument metadata dictionary.

    Raises:
        KeyError: If the key is unknown.
    """
    if key not in INSTRUMENTS:
        raise KeyError(f"Unknown ICH instrument: {key!r}")
    return INSTRUMENTS[key]


def list_instruments() -> list[dict[str, Any]]:
    """Return all instruments with their canonical keys embedded.

    Returns:
        List of instrument dicts including a ``key`` field.
    """
    result: list[dict[str, Any]] = []
    for key in INSTRUMENT_CHOICES:
        item = dict(INSTRUMENTS[key])
        item["key"] = key
        result.append(item)
    return result


def instrument_label(key: str) -> str:
    """Build a UI label like ``古筝 (guzheng)``.

    Args:
        key: Canonical instrument id.

    Returns:
        Human-readable bilingual label.
    """
    meta = get_instrument(key)
    return f"{meta['zh']} ({meta['en']})"
