"""Tests for the denominator, metadata registration, and shrinking controls."""

from pathlib import Path
import unittest

from .campaign import environment
from .controls import run_controls
from .inventory import ENTRIES, GROUPS, rows, validate_inventory, validate_runtime
from .properties import PROPERTIES


HERE = Path(__file__).resolve().parent


class HarnessTest(unittest.TestCase):
    def test_inventory_matches_fixed_denominator(self):
        counts = validate_inventory()
        self.assertEqual(len(ENTRIES), 62)
        self.assertEqual(counts, dict(GROUPS))
        self.assertEqual(sum(counts.values()), 62)
        self.assertEqual(len({entry.name for entry in ENTRIES}), 62)

    def test_actual_installed_exports_are_callable(self):
        validate_runtime()
        self.assertEqual(environment()["torchvision"].split("+")[0], "0.29.1")

    def test_every_inventory_row_maps_to_a_property_and_check(self):
        for entry in ENTRIES:
            for property_id in entry.properties:
                prop = PROPERTIES[property_id]
                self.assertEqual(prop.transform, entry.name)
                self.assertTrue(callable(prop.check))
                self.assertTrue(prop.description)
                self.assertTrue(prop.oracle)

    def test_controls_detect_and_shrink_known_counterexamples(self):
        result = run_controls(HERE / "evidence" / "test-controls")
        self.assertTrue(result["all_controls_detected_and_shrunk"])
        self.assertFalse(result["included_in_defect_statistics"])
        self.assertEqual([item["calls"] > 0 for item in result["controls"]], [True, True, True])

    def test_manifest_contains_all_properties(self):
        self.assertEqual(len(PROPERTIES), 68)
        self.assertEqual(sum(prop.boundary for prop in PROPERTIES.values()), 5)
        self.assertEqual(len(rows()), 62)


if __name__ == "__main__":
    unittest.main()

