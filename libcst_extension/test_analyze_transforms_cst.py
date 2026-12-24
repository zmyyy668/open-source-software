import csv
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from analyze_transforms_cst import SourceError, analyze, compare  # noqa: E402
from verify_against_ast import build_report  # noqa: E402


SCRIPT = HERE / 'analyze_transforms_cst.py'
MODULE = 'torchvision/transforms/v2'


class AnalyzeTransformsCSTTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def fixture(self, version, exports, implementation, archive=False, encoding='utf-8'):
        files = {f'{MODULE}/__init__.py': exports, f'{MODULE}/_geometry.py': implementation}
        if archive:
            target = self.root / f'{version}.zip'
            with ZipFile(target, 'w') as output:
                for name, source in files.items():
                    output.writestr(f'vision-{version}/{name}', source.encode(encoding))
            return target
        target = self.root / version
        for name, source in files.items():
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(source.encode(encoding))
        return target

    def test_reexport_inherited_constructor_and_all_parameter_kinds_from_zip(self):
        source = self.fixture('a', 'from ._geometry import Transform as Resize', '''
class Parent:
    def __init__(
        self, x, /, y=None, *args, flag, enabled=True, **options
    ):
        pass

class Transform(Parent):
    pass
''', archive=True)
        result = analyze(source, ['Resize', 'Private'])
        self.assertEqual(list(result), ['Resize'])
        self.assertEqual(result['Resize'].constructor, 'Parent')
        self.assertEqual(result['Resize'].source_path, f'{MODULE}/_geometry.py')
        self.assertEqual(result['Resize'].source_line, 3)
        self.assertEqual([(p.name, p.kind, p.position, p.required, p.default) for p in result['Resize'].parameters], [
            ('x', 'positional_only', 1, True, ''),
            ('y', 'positional_or_keyword', 2, False, 'None'),
            ('args', 'var_positional', 3, False, ''),
            ('flag', 'keyword_only', 4, True, ''),
            ('enabled', 'keyword_only', 5, False, 'True'),
            ('options', 'var_keyword', 6, False, ''),
        ])

    def test_bare_star_is_not_a_parameter_and_receiver_is_always_skipped(self):
        source = self.fixture('a', 'from ._geometry import Resize', '''
class Resize:
    def __init__(self, *, flag, enabled=True, **options):
        pass
''')
        result = analyze(source, ['Resize'])['Resize']
        self.assertEqual([(p.name, p.kind, p.position, p.required) for p in result.parameters], [
            ('flag', 'keyword_only', 1, True),
            ('enabled', 'keyword_only', 2, False),
            ('options', 'var_keyword', 3, False),
        ])

    def test_module_name_alias_resolves_to_assigned_class(self):
        source = self.fixture('a', 'from ._geometry import Resize', '''
class ActualImplementation:
    def __init__(self, size, flag):
        pass

Resize = ActualImplementation
''')
        result = analyze(source, ['Resize'])['Resize']
        self.assertEqual(result.constructor, 'ActualImplementation')
        self.assertEqual(result.source_line, 3)
        self.assertEqual([(p.name, p.position, p.required) for p in result.parameters], [
            ('size', 1, True), ('flag', 2, True),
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

    def test_common_default_expressions_use_canonical_text(self):
        source = self.fixture('a', 'from ._geometry import Resize', '''
class Resize:
    def __init__(
        self, a=0x10, b=.5, c="warn", d=(3.0/4.0,4.0/3.0), e=[1,],
        f={'x': "y"}, g=(1,), h=not True, i=-2**2, j=InterpolationMode.BILINEAR,
        k=f(1, x=2, *args, **kw), l=a[1:3:2], m=a if b else c,
        n=1 < x <= 3, o=True and False, p={1, 2}, q=..., r=float('inf'),
    ):
        pass
''')
        defaults = {parameter.name: parameter.default
                    for parameter in analyze(source, ['Resize'])['Resize'].parameters}
        self.assertEqual(defaults, {
            'a': '16', 'b': '0.5', 'c': "'warn'", 'd': '(3.0 / 4.0, 4.0 / 3.0)',
            'e': '[1]', 'f': "{'x': 'y'}", 'g': '(1,)', 'h': 'not True', 'i': '-2 ** 2',
            'j': 'InterpolationMode.BILINEAR', 'k': "f(1, *args, x=2, **kw)",
            'l': 'a[1:3:2]', 'm': 'a if b else c', 'n': '1 < x <= 3',
            'o': 'True and False', 'p': '{1, 2}', 'q': '...', 'r': "float('inf')",
        })

    def test_cli_writes_both_tables(self):
        versions = [self.fixture(version, 'from ._geometry import Resize',
                                 f'class Resize:\n    def __init__(self, size, *, flag={value}): pass\n')
                    for version, value in [('a', 'False'), ('b', 'True')]]
        output = self.root / 'output'
        result = subprocess.run(
            [sys.executable, str(SCRIPT), '--source', f'a={versions[0]}',
             '--source', f'b={versions[1]}', '--out-dir', str(output)],
            check=True, capture_output=True, text=True, encoding='utf-8',
        )
        self.assertIn('2 versions, 4 signature rows, 1 changes', result.stdout)
        with (output / 'api-diff.csv').open(encoding='utf-8-sig', newline='') as stream:
            [record] = list(csv.DictReader(stream))
        self.assertEqual((record['before_default'], record['after_default']), ('False', 'True'))
        self.assertEqual(record['before_source_path'], f'{MODULE}/_geometry.py')
        self.assertTrue((output / 'signatures.csv').is_file())

    def test_parity_report_confirms_equal_rows_and_csv_bytes(self):
        versions = [self.fixture(version, 'from ._geometry import Resize',
                                 f'class Resize:\n    def __init__(self, size, *, antialias={value}): pass\n')
                    for version, value in [('a', '"warn"'), ('b', 'True')]]
        report = build_report([('a', versions[0]), ('b', versions[1])])
        self.assertTrue(report['passed'])
        self.assertEqual(report['signature_rows']['libcst_rows'], 4)
        self.assertEqual(report['api_diff_rows']['libcst_rows'], 1)
        self.assertTrue(report['signatures_csv']['byte_equal'])
        self.assertTrue(report['api_diff_csv']['byte_equal'])

    def test_missing_package_fails_without_writing_evidence(self):
        source = self.root / 'missing'
        result = subprocess.run(
            [sys.executable, str(SCRIPT), '--source', f'a={source}',
             '--source', f'b={source}', '--out-dir', str(self.root / 'output')],
            capture_output=True, text=True, encoding='utf-8',
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn('missing torchvision/transforms/v2/__init__.py', result.stderr)
        self.assertFalse((self.root / 'output').exists())

    def test_syntax_error_is_reported_without_writing_evidence(self):
        bad = self.fixture('bad', 'from ._geometry import Resize', 'class Resize:\n    def __init__(self, size=): pass\n')
        good = self.fixture('good', 'from ._geometry import Resize', 'class Resize:\n    def __init__(self, size): pass\n')
        result = subprocess.run(
            [sys.executable, str(SCRIPT), '--source', f'bad={bad}', '--source', f'good={good}',
             '--out-dir', str(self.root / 'output')],
            capture_output=True, text=True, encoding='utf-8', errors='replace',
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn('error:', result.stderr)
        self.assertFalse((self.root / 'output').exists())

    def test_archive_with_duplicate_package_trees_is_rejected(self):
        target = self.root / 'duplicate.zip'
        with ZipFile(target, 'w') as output:
            for prefix in ('one', 'two'):
                output.writestr(f'{prefix}/{MODULE}/__init__.py', 'from ._geometry import Resize\n')
                output.writestr(f'{prefix}/{MODULE}/_geometry.py', 'class Resize:\n    def __init__(self, size): pass\n')
        with self.assertRaisesRegex(SourceError, 'archive contains multiple trees'):
            analyze(target, ['Resize'])

    def test_cyclic_inheritance_is_rejected(self):
        source = self.fixture('a', 'from ._geometry import Resize', '''
class Resize(Parent):
    pass

class Parent(Resize):
    pass
''')
        with self.assertRaisesRegex(SourceError, 'cyclic inheritance'):
            analyze(source, ['Resize'])

    def test_unsupported_inherited_constructor_is_rejected(self):
        source = self.fixture('a', 'from ._geometry import Resize', '''
class Parent:
    pass

class Resize(Parent):
    pass
''')
        with self.assertRaisesRegex(SourceError, 'unsupported inherited constructor'):
            analyze(source, ['Resize'])

    def test_zip_source_with_encoding_cookie_is_decoded(self):
        source = self.fixture('a', 'from ._geometry import Resize', '''# -*- coding: latin-1 -*-
# Café: the source file is not UTF-8.
class Resize:
    def __init__(self, size=1):
        pass
''', archive=True, encoding='latin-1')
        result = analyze(source, ['Resize'])['Resize']
        self.assertEqual(result.source_line, 4)
        self.assertEqual(result.parameters[0].default, '1')


if __name__ == '__main__':
    unittest.main()
