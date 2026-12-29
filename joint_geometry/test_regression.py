import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from torchvision import tv_tensors

from joint_geometry.regression import DIRECTED_CASES, exercise, pipeline, run


ROOT = Path(__file__).resolve().parents[1]


class JointGeometryRegressionTest(unittest.TestCase):
    def test_directed_crop_and_sampling_boundaries(self):
        cases = {case.name: case for case in DIRECTED_CASES}
        checks = {
            'clipped-and-removed': {'box_degenerate_after_crop', 'box_partially_clipped'},
            'empty-target': {'empty_target'},
            'overlapping-instances': {'multiple_instances'},
            'downsample-drops-mask-pixel': {'nondegenerate_box_with_empty_mask'},
        }
        for name, expected in checks.items():
            with self.subTest(case=name):
                self.assertTrue(expected.issubset(exercise(cases[name])))

    def test_seeded_campaign_passes_and_records_coverage(self):
        report = run()
        self.assertIsNone(report['failure'], report['failure'])
        self.assertEqual((report['cases'], report['executed'], report['passed']), (135, 135, 135))
        for name in ('empty_target', 'box_partially_clipped', 'box_degenerate_after_crop',
                     'multiple_instances', 'nondegenerate_box_with_empty_mask'):
            self.assertGreater(report['coverage_among_passed_cases'][name], 0, name)

    def test_oracle_detects_independent_image_box_and_mask_errors(self):
        case = next(case for case in DIRECTED_CASES if case.name == 'full-canvas-box')
        transform = pipeline(case)
        for component in ('image', 'boxes', 'masks'):
            def desynchronized(sample):
                image, target = transform(sample)
                if component == 'image':
                    image[0, 0, 0] = 0
                elif component == 'boxes':
                    target['boxes'][0, 0] += 1
                else:
                    target['masks'] = tv_tensors.Mask(target['masks'].flip(0))
                return image, target

            with self.subTest(component=component):
                with self.assertRaisesRegex(AssertionError, f'{component} differ'):
                    exercise(case, desynchronized)

    def test_cli_writes_report_to_requested_path(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'results' / 'cpu.json'
            result = subprocess.run(
                [sys.executable, '-m', 'joint_geometry.regression', '--output', str(output)],
                cwd=ROOT, capture_output=True, encoding='utf-8',
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(output.read_text(encoding='utf-8'))
            self.assertEqual(report, run())


if __name__ == '__main__':
    unittest.main()
