import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from compare_transforms import analyze, compare


SCRIPT = Path(__file__).with_name('compare_transforms.py')
MODULE = 'torchvision/transforms/v2'


class CompareTransformsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def fixture(self, version, exports, implementation, archive=False):
        files = {f'{MODULE}/__init__.py': exports, f'{MODULE}/_geometry.py': implementation}
        if archive:
            target = self.root / f'{version}.zip'
            with ZipFile(target, 'w') as output:
                for name, source in files.items():
                    output.writestr(f'vision-{version}/{name}', source)
            return target
        target = self.root / version
        for name, source in files.items():
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding='utf-8')
        return target

    def test_reexport_inherited_constructor_and_all_parameter_kinds(self):
        source = self.fixture('a', 'from ._geometry import Transform as Resize', '''
class Parent:
    def __init__(self, x, /, y=None, *args, flag, enabled=True, **options):
        pass

class Transform(Parent):
    pass
''', archive=True)
        result = analyze(source, ['Resize', 'Private'])
        self.assertEqual(list(result), ['Resize'])
        self.assertEqual(result['Resize'].constructor, 'Parent')
        self.assertEqual(result['Resize'].source_line, 3)
        self.assertEqual([(p.name, p.kind, p.required, p.default) for p in result['Resize'].parameters], [
            ('x', 'positional_only', True, ''), ('y', 'positional_or_keyword', False, 'None'),
            ('args', 'var_positional', False, ''), ('flag', 'keyword_only', True, ''),
            ('enabled', 'keyword_only', False, 'True'), ('options', 'var_keyword', False, ''),
        ])

    def test_compare_detects_presence_defaults_kind_and_common_order(self):
        left = self.fixture('a', 'from ._geometry import Resize, Pad', '''
class Resize:
    def __init__(self, size, old=1, moved=1, antialias=None, *, flag=True):
        pass

class Pad:
    def __init__(self, padding):
        pass
''')
        right = self.fixture('b', 'from ._geometry import Resize, CenterCrop', '''
class Resize:
    def __init__(self, size, antialias=True, moved=1, new=2, flag=True):
        pass

class CenterCrop:
    def __init__(self, size):
        pass
''', archive=True)
        names = ('Resize', 'Pad', 'CenterCrop')
        rows = set(row[2:5] for row in compare([('a', analyze(left, names)), ('b', analyze(right, names))]))
        self.assertEqual(rows, {
            ('CenterCrop', '', 'class_added'), ('Pad', '', 'class_removed'),
            ('Resize', 'old', 'parameter_removed'), ('Resize', 'new', 'parameter_added'),
            ('Resize', 'antialias', 'default_changed'), ('Resize', 'flag', 'kind_changed'),
            ('Resize', 'antialias', 'order_changed'), ('Resize', 'moved', 'order_changed'),
        })

    def test_cli_writes_both_tables(self):
        versions = [self.fixture(version, 'from ._geometry import Resize',
                                 f'class Resize:\n    def __init__(self, size, *, flag={value}): pass\n')
                    for version, value in [('a', 'False'), ('b', 'True')]]
        output = self.root / 'output'
        result = subprocess.run([sys.executable, str(SCRIPT), '--source', f'a={versions[0]}',
                                 '--source', f'b={versions[1]}', '--out-dir', str(output)],
                                check=True, capture_output=True, text=True)
        self.assertIn('2 versions, 4 signature rows, 1 changes', result.stdout)
        with (output / 'api-diff.csv').open(encoding='utf-8-sig', newline='') as stream:
            [record] = list(csv.DictReader(stream))
        self.assertEqual((record['before_default'], record['after_default']), ('False', 'True'))
        self.assertEqual(record['before_source_path'], f'{MODULE}/_geometry.py')
        self.assertTrue((output / 'signatures.csv').is_file())

    def test_missing_package_fails_without_writing_evidence(self):
        source = self.root / 'missing'
        result = subprocess.run([sys.executable, str(SCRIPT), '--source', f'a={source}',
                                 '--source', f'b={source}', '--out-dir', str(self.root / 'output')],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn('missing torchvision/transforms/v2/__init__.py', result.stderr)
        self.assertFalse((self.root / 'output').exists())


if __name__ == '__main__':
    unittest.main()
