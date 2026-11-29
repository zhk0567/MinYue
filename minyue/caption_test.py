"""Unit tests for ICH caption and payload builders."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from minyue.caption import build_ich_caption, build_ich_request_payload
from minyue.config import get_ich_dit_checkpoint, resolve_ich_output_dir
from minyue.instruments import GENRE_GUOFENG, GENRE_TRADITIONAL


class TestBuildIchCaption(unittest.TestCase):
    """Tests for build_ich_caption."""

    def test_traditional_solo_includes_instrument_and_avoid_pollution(self) -> None:
        caption = build_ich_caption(
            ["guzheng"],
            genre=GENRE_TRADITIONAL,
            texture="solo",
            mood="calm",
        )
        self.assertIn("guzheng", caption)
        self.assertIn("solo", caption)
        self.assertIn("Avoid modern drum kit", caption)
        self.assertIn("no pop vocal", caption)

    def test_guofeng_mentions_mandarin_and_instruments(self) -> None:
        caption = build_ich_caption(
            ["erhu", "dizi"],
            genre=GENRE_GUOFENG,
            texture="duo",
        )
        self.assertIn("Mandarin", caption)
        self.assertIn("erhu", caption)
        self.assertIn("dizi", caption)

    def test_unknown_instrument_raises(self) -> None:
        with self.assertRaises(KeyError):
            build_ich_caption(["not_a_real_instrument"])

    def test_empty_instruments_raises(self) -> None:
        with self.assertRaises(ValueError):
            build_ich_caption([])


class TestBuildIchRequestPayload(unittest.TestCase):
    """Tests for build_ich_request_payload."""

    def test_instrumental_payload_forces_instrumental_lyrics(self) -> None:
        payload = build_ich_request_payload(
            instruments=["pipa"],
            genre=GENRE_TRADITIONAL,
            lyrics="should be ignored",
        )
        self.assertTrue(payload["instrumental"])
        self.assertEqual(payload["lyrics"], "[Instrumental]")
        self.assertEqual(payload["vocal_language"], "unknown")
        self.assertIn("pipa", payload["prompt"])

    def test_guofeng_payload_keeps_lyrics_and_zh(self) -> None:
        payload = build_ich_request_payload(
            instruments=["erhu"],
            genre=GENRE_GUOFENG,
            lyrics="[Verse 1]\n测试",
            language="zh",
        )
        self.assertFalse(payload["instrumental"])
        self.assertIn("测试", payload["lyrics"])
        self.assertEqual(payload["vocal_language"], "zh")

    def test_env_checkpoint_injected_as_model(self) -> None:
        with patch.dict(os.environ, {"ICH_DIT_CHECKPOINT": "acestep-v15-ich-sft"}):
            payload = build_ich_request_payload(instruments=["xiao"])
        self.assertEqual(payload["model"], "acestep-v15-ich-sft")


class TestIchConfig(unittest.TestCase):
    """Tests for ICH config helpers."""

    def test_get_ich_dit_checkpoint_empty(self) -> None:
        with patch.dict(os.environ, {"ICH_DIT_CHECKPOINT": ""}, clear=False):
            os.environ.pop("ICH_DIT_CHECKPOINT", None)
            self.assertIsNone(get_ich_dit_checkpoint())

    def test_resolve_output_dir_default(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ICH_OUTPUT_DIR", None)
            path = resolve_ich_output_dir("/tmp/proj")
            self.assertTrue(str(path).replace("\\", "/").endswith("output/generate"))


if __name__ == "__main__":
    unittest.main()
