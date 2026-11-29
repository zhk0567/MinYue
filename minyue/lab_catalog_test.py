"""Unit tests for ICH solo listening catalog."""

from __future__ import annotations

import unittest

from minyue.instruments import INSTRUMENT_CHOICES
from minyue.lab_catalog import OUT_OF_SCOPE_MULTI, build_catalog


class TestLabCatalogSolo(unittest.TestCase):
    """Catalog must list every instrument and stay single-instrument."""

    def test_lists_all_instruments(self) -> None:
        catalog = build_catalog()
        keys = [item["key"] for item in catalog["instruments"]]
        self.assertEqual(keys, INSTRUMENT_CHOICES)

    def test_ready_slots_are_solo_only(self) -> None:
        catalog = build_catalog()
        for item in catalog["instruments"]:
            for sample in item["samples"]:
                self.assertEqual(sample["texture"], "solo")
                self.assertEqual(sample["instruments"], [item["key"]])

    def test_multi_tracks_are_out_of_scope(self) -> None:
        catalog = build_catalog()
        oos_ids = {row["eval_id"] for row in catalog["out_of_scope_multi"]}
        for row in OUT_OF_SCOPE_MULTI:
            self.assertIn(row["eval_id"], oos_ids)
        main_ids = {
            sample["eval_id"]
            for item in catalog["instruments"]
            for sample in item["samples"]
        }
        self.assertNotIn("inst_dizi_xiao_duo", main_ids)
        self.assertNotIn("gf_erhu_ballad", main_ids)


if __name__ == "__main__":
    unittest.main()
