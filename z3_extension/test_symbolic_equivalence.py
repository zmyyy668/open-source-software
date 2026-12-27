import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import z3


HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from symbolic_equivalence import (  # noqa: E402
    build_properties,
    build_report,
    format_markdown,
    run_all,
    run_property,
)

SCRIPT = HERE / "symbolic_equivalence.py"


class SymbolicEquivalenceTest(unittest.TestCase):
    def test_z3_is_importable_and_versioned(self):
        self.assertTrue(z3.get_version_string())

    def test_all_correct_properties_are_proved(self):
        for prop in build_properties():
            if not prop[4]:  # 跳过故意写错的反例控制项
                continue
            result = run_property(*prop)
            self.assertTrue(result["proved"], f"{result['id']} 应被证明，实际：{result}")

    def test_negative_control_yields_counterexample(self):
        negative = next(prop for prop in build_properties() if not prop[4])
        result = run_property(*negative)
        self.assertFalse(result["proved"])
        self.assertIsNotNone(result["counterexample"])

    def test_report_summary_counts_match_results(self):
        report = build_report(run_all())
        results = report["properties"]
        self.assertEqual(report["summary"]["proved"],
                         sum(1 for r in results if r["proved"]))
        self.assertEqual(report["summary"]["counterexamples"],
                         sum(1 for r in results if not r["proved"]))
        self.assertTrue(report["summary"]["all_expected_outcomes"])
        self.assertEqual(report["summary"]["total"], len(build_properties()))

    def test_markdown_renders_one_row_per_property(self):
        report = build_report(run_all())
        markdown = format_markdown(report)
        self.assertIn("# z3 符号等价性验证报告", markdown)
        self.assertEqual(markdown.count("| 编号 |"), 1)
        self.assertIn("已证明", markdown)
        self.assertIn("反例", markdown)

    def test_cli_writes_json_and_markdown(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "evidence"
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--out-dir", str(output)],
                check=True, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(result.returncode, 0)
            self.assertIn("已证明", result.stdout)
            report = json.loads((output / "verification-report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["summary"]["total"], len(build_properties()))
            self.assertTrue((output / "verification-report.md").is_file())


if __name__ == "__main__":
    unittest.main()
