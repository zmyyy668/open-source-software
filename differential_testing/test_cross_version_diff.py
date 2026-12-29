from copy import deepcopy
import inspect
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import torch


HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import cross_version_diff as differential
from cross_version_diff import (  # noqa: E402
    build_snapshot,
    diff_snapshots,
    load_snapshot,
    make_inputs,
    pixelwise_max_abs_diff,
    signature,
)

SCRIPT = HERE / "cross_version_diff.py"
GOLDEN = HERE / "evidence" / "snapshot-antialias-true.json"


class CrossVersionDiffTest(unittest.TestCase):
    def test_build_snapshot_is_deterministic(self):
        self.assertEqual(build_snapshot(True), build_snapshot(True))

    def test_snapshot_matches_golden_baseline(self):
        """语义回归：当前版本的 antialias=true 快照应与固化基线逐字节一致。"""
        golden = load_snapshot(GOLDEN)["recipes"]
        self.assertEqual(build_snapshot(True), golden)

    def test_antialias_diff_detected_on_resize_family(self):
        diff = diff_snapshots({"recipes": build_snapshot(None)}, {"recipes": build_snapshot(True)})
        changed = {d["key"] for d in diff if d["changed"]}
        self.assertIn("resize|checkerboard_11x13", changed)
        self.assertIn("randomresizedcrop|checkerboard_11x13", changed)

    def test_non_antialias_recipes_are_unchanged(self):
        diff = diff_snapshots({"recipes": build_snapshot(None)}, {"recipes": build_snapshot(True)})
        changed = {d["key"] for d in diff if d["changed"]}
        for recipe in ("centercrop", "pad", "randomhorizontalflip",
                       "randomverticalflip", "randomcrop", "randomrotation", "randomaffine"):
            self.assertFalse(any(k.startswith(recipe + "|") for k in changed), recipe)

    def test_pixelwise_diff_reproduces_report_number(self):
        pixel = pixelwise_max_abs_diff(None, True)
        self.assertAlmostEqual(pixel["resize|checkerboard_11x13"], 0.3766, places=3)

    def test_pixelwise_diff_is_zero_for_identical_settings(self):
        pixel = pixelwise_max_abs_diff(True, True)
        self.assertIn("randomresizedcrop|checkerboard_11x13", pixel)
        for key, maximum in pixel.items():
            with self.subTest(recipe=key):
                self.assertEqual(maximum, 0.0)

    def test_snapshot_detects_shape_and_dtype_changes_with_identical_bytes(self):
        original = torch.arange(12, dtype=torch.float32).reshape(3, 4)
        before = signature(original)
        for field, output in (
            ("shape", original.reshape(2, 6)),
            ("dtype", original.view(torch.int32)),
        ):
            with self.subTest(field=field):
                after = signature(output)
                self.assertEqual(before["sha256"], after["sha256"])
                diff = diff_snapshots({"recipes": {"case": before}}, {"recipes": {"case": after}})
                self.assertEqual([row["key"] for row in diff], ["case"])
                self.assertIn(f"{field} changed", diff[0]["reason"])

    def test_signature_is_stable(self):
        t = torch.arange(12, dtype=torch.float32).reshape(3, 4)
        self.assertEqual(signature(t), signature(t.clone()))
        self.assertEqual(signature(t)["numel"], 12)
        self.assertEqual(signature(t)["sha256"], signature(t.clone())["sha256"])

    def test_inputs_are_version_independent(self):
        inputs = make_inputs()
        self.assertEqual(set(inputs), {"checkerboard_11x13", "gradient_8x8", "pattern_16x20"})
        self.assertEqual(tuple(inputs["checkerboard_11x13"].shape), (3, 11, 13))

    def test_native_snapshot_omits_antialias_in_every_resize_recipe(self):
        resize = differential.v2.Resize
        crop = differential.v2.RandomResizedCrop
        with patch.object(differential.v2, "Resize", wraps=resize) as resize_calls:
            with patch.object(differential.v2, "RandomResizedCrop", wraps=crop) as crop_calls:
                recipes = build_snapshot(differential.NATIVE_DEFAULT)
        self.assertEqual(len(recipes), 30)
        self.assertEqual(resize_calls.call_count, 2)
        self.assertEqual(crop_calls.call_count, 1)
        for call in resize_calls.call_args_list + crop_calls.call_args_list:
            self.assertNotIn("antialias", call.kwargs)

    def test_diff_rejects_snapshots_of_different_input_batches(self):
        before = {"inputs": {"image": {"sha256": "before"}}, "recipes": {}}
        after = deepcopy(before)
        after["inputs"]["image"]["sha256"] = "after"
        with self.assertRaisesRegex(ValueError, "input signatures"):
            diff_snapshots(before, after)

    def test_cli_writes_one_native_snapshot_and_reports_actual_versions(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "results"
            path = output / "native.json"
            subprocess.run(
                [sys.executable, str(SCRIPT), "--snapshot", str(path)],
                check=True, capture_output=True, encoding="utf-8",
            )
            self.assertEqual(list(output.iterdir()), [path])
            snapshot = load_snapshot(path)
            self.assertEqual(snapshot["meta"]["antialias"], "default")
            self.assertEqual(snapshot["meta"]["torchvision_version"], differential.torchvision.__version__)
            for cls in (differential.v2.Resize, differential.v2.RandomResizedCrop):
                default = inspect.signature(cls).parameters["antialias"].default
                self.assertEqual(snapshot["meta"]["antialias_defaults"][cls.__name__], repr(default))
            self.assertEqual(snapshot["inputs"], {key: signature(img) for key, img in make_inputs().items()})
            self.assertEqual(len(snapshot["recipes"]), 30)
            comparison = subprocess.run(
                [sys.executable, str(SCRIPT), "--diff", str(path), str(path)],
                check=True, capture_output=True, encoding="utf-8",
            )
            self.assertIn(differential.torchvision.__version__, comparison.stdout)
            self.assertIn("0 / 30", comparison.stdout)

    def test_cli_writes_snapshots_and_diff(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "evidence"
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--out-dir", str(output)],
                check=True, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(result.returncode, 0)
            self.assertTrue((output / "snapshot-antialias-none.json").is_file())
            self.assertTrue((output / "snapshot-antialias-true.json").is_file())
            diff = json.loads((output / "diff-antialias-none-vs-true.json").read_text(encoding="utf-8"))
            self.assertTrue(diff["diff"])
            self.assertIn("resize|checkerboard_11x13", diff["pixelwise_max_abs_diff"])


if __name__ == "__main__":
    unittest.main()
