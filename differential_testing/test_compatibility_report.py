import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "compatibility_report.py"
API_DIFF = HERE.parent / "evidence" / "tagged-source" / "api-diff.csv"
SNAPSHOTS = HERE / "evidence" / "native-default"
BEFORE = SNAPSHOTS / "torchvision-0.16.2.json"
AFTER = SNAPSHOTS / "torchvision-0.17.2.json"


class CompatibilityReportTest(unittest.TestCase):
    def run_report(self, output, *, before=BEFORE, after=AFTER, api_diff=API_DIFF):
        return subprocess.run(
            [
                sys.executable, "-X", "utf8", "-S", str(SCRIPT),
                "--api-diff", str(api_diff), "--before", str(before),
                "--after", str(after), "--out", str(output),
            ],
            capture_output=True, encoding="utf-8", check=False,
        )

    def test_known_versions_generate_deterministic_report(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "reports" / "upgrade.md"
            result = self.run_report(output)
            self.assertEqual(result.returncode, 0, result.stderr)
            first_report = output.read_bytes()
            result = self.run_report(output)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(output.read_bytes(), first_report)

        report = first_report.decode("utf-8")
        for text in (
            "0.16.2+cpu", "0.17.2+cpu", "2.1.2+cpu", "2.2.2+cpu",
            "静态 API 差异 **2** 项", "共 **30** 项", "变化 **9** 项", "一致 **21** 项",
            "| `Resize` | `antialias` | `default_changed` | `'warn'` | `True` |",
            "| `RandomResizedCrop` | `antialias` | `default_changed` | `'warn'` | `True` |",
            "包含 Resize", "torchvision-0.16.2.json", "torchvision-0.17.2.json", "api-diff.csv",
        ):
            with self.subTest(text=text):
                self.assertIn(text, report)

    def test_rejects_input_mismatch_without_writing_report(self):
        with tempfile.TemporaryDirectory() as directory:
            snapshot = json.loads(AFTER.read_text(encoding="utf-8"))
            snapshot["inputs"]["checkerboard_11x13"]["sha256"] = "other-input"
            after = Path(directory) / "different.json"
            after.write_text(json.dumps(snapshot), encoding="utf-8")
            output = Path(directory) / "report.md"

            result = self.run_report(output, after=after)

            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("输入签名不一致", result.stderr)
            self.assertFalse(output.exists())

    def test_runtime_only_change_remains_visible(self):
        with tempfile.TemporaryDirectory() as directory:
            snapshot = json.loads(AFTER.read_text(encoding="utf-8"))
            snapshot["recipes"]["pad|checkerboard_11x13"]["sha256"] = "changed-pad"
            after = Path(directory) / "other-version.json"
            after.write_text(json.dumps(snapshot), encoding="utf-8")
            output = Path(directory) / "report.md"

            result = self.run_report(output, after=after)

            self.assertEqual(result.returncode, 0, result.stderr)
            report = output.read_text(encoding="utf-8")
            self.assertIn("静态 API 差异 **2** 项", report)
            self.assertIn("变化 **10** 项", report)
            self.assertIn(r"| `pad\|checkerboard_11x13` | 变化 | SHA-256 | 未关联 |", report)

    def test_missing_static_span_is_reported_without_hiding_runtime_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.md"
            result = self.run_report(output, before=AFTER, after=BEFORE)

            self.assertEqual(result.returncode, 0, result.stderr)
            report = output.read_text(encoding="utf-8")
            self.assertIn("静态差异表没有此版本跨度的记录", report)
            self.assertIn("变化 **9** 项", report)

    def test_refuses_to_overwrite_an_input_file(self):
        with tempfile.TemporaryDirectory() as directory:
            api_diff = Path(directory) / "api-diff.csv"
            original = API_DIFF.read_bytes()
            api_diff.write_bytes(original)

            result = self.run_report(api_diff, api_diff=api_diff)

            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("输出路径不能覆盖输入证据", result.stderr)
            self.assertEqual(api_diff.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
