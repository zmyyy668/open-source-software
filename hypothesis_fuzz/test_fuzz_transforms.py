import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import torch


HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from fuzz_transforms import (  # noqa: E402
    PROPERTIES,
    build_report,
    check_centercrop,
    check_hflip_identity_wrong,
    check_hflip_involution,
    check_pad,
    check_randomcrop,
    check_resize,
    make_boxes,
    make_image,
    make_masks,
    run_all,
    run_property,
)

SCRIPT = HERE / "fuzz_transforms.py"


class FuzzTransformsTest(unittest.TestCase):
    def test_valid_properties_find_no_violation_with_small_fuzz(self):
        for prop in PROPERTIES:
            if not prop[4]:  # 跳过反例控制项
                continue
            result = run_property(*prop, max_examples=20)
            self.assertTrue(result["proved_valid"], f"{result['id']} 应无违反，实际：{result}")

    def test_negative_control_finds_counterexample(self):
        negative = next(prop for prop in PROPERTIES if not prop[4])
        result = run_property(*negative, max_examples=20)
        self.assertFalse(result["proved_valid"])
        self.assertIsNotNone(result["counterexample"])

    def test_check_functions_direct(self):
        check_centercrop(10, 12, 5, 6)
        check_centercrop(10, 12, 20, 25)  # crop > input 时补齐
        check_resize(10, 12, 8, 9)
        check_hflip_involution(10, 12, 3)
        check_randomcrop(10, 12, 5, 6)
        check_pad(10, 12, 2, 3, 4, 5)
        with self.assertRaises(AssertionError):
            check_hflip_identity_wrong(10, 12)

    def test_make_image_is_deterministic(self):
        self.assertTrue(torch.equal(make_image(3, 7, 9), make_image(3, 7, 9)))
        self.assertEqual(tuple(make_image(3, 7, 9).shape), (3, 7, 9))

    def test_make_boxes_are_valid_xyxy(self):
        for h, w, n in [(1, 1, 0), (5, 7, 4), (20, 30, 6)]:
            boxes = make_boxes(n, h, w)
            self.assertEqual(len(boxes), n)
            for x0, y0, x1, y1 in boxes:
                self.assertTrue(0 <= x0 < x1 <= w, (x0, x1, w))
                self.assertTrue(0 <= y0 < y1 <= h, (y0, y1, h))

    def test_make_masks_cover_boxes(self):
        h, w, n = 10, 12, 3
        boxes = make_boxes(n, h, w)
        masks = make_masks(n, h, w, boxes)
        self.assertEqual(tuple(masks.shape), (n, h, w))
        for i, (x0, y0, x1, y1) in enumerate(boxes):
            region = masks[i, int(y0):int(y1), int(x0):int(x1)]
            self.assertTrue(region.all())

    def test_report_summary_counts(self):
        report = build_report(run_all(max_examples=5), max_examples=5)
        results = report["properties"]
        self.assertEqual(report["summary"]["total"], len(PROPERTIES))
        self.assertEqual(report["summary"]["no_violation"],
                         sum(1 for r in results if r["proved_valid"]))
        self.assertEqual(report["summary"]["violation"],
                         sum(1 for r in results if not r["proved_valid"]))
        self.assertTrue(report["summary"]["all_expected_outcomes"])

    def test_cli_writes_json_and_markdown(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "evidence"
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--max-examples", "10",
                 "--out-dir", str(output)],
                check=True, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(result.returncode, 0)
            self.assertIn("未发现反例", result.stdout)
            report = json.loads((output / "fuzz-report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["summary"]["total"], len(PROPERTIES))
            self.assertTrue((output / "fuzz-report.md").is_file())


if __name__ == "__main__":
    unittest.main()
