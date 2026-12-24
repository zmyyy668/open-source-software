"""Compare the LibCST analyzer with the repository's existing AST baseline."""

import argparse
import hashlib
import importlib.metadata
from itertools import zip_longest
import json
from pathlib import Path
import platform
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for directory in (ROOT, HERE):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

import analyze_transforms_cst as cst_analyzer  # noqa: E402
import compare_transforms as ast_analyzer  # noqa: E402


def _sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def _row_comparison(left, right):
    mismatches = []
    for index, (left_row, right_row) in enumerate(zip_longest(left, right)):
        if left_row == right_row:
            continue
        mismatches.append({
            'row': index + 1,
            'ast': None if left_row is None else list(left_row),
            'libcst': None if right_row is None else list(right_row),
        })
        if len(mismatches) == 20:
            break
    return {
        'ast_rows': len(left),
        'libcst_rows': len(right),
        'equal': not mismatches and len(left) == len(right),
        'mismatches_shown': len(mismatches),
        'mismatches': mismatches,
    }


def build_report(sources):
    ast_versions = [(tag, ast_analyzer.analyze(path, ast_analyzer.CLASSES)) for tag, path in sources]
    cst_versions = [(tag, cst_analyzer.analyze(path, cst_analyzer.CLASSES)) for tag, path in sources]
    ast_signatures = list(ast_analyzer.inventory(ast_versions))
    cst_signatures = list(cst_analyzer.inventory(cst_versions))
    ast_changes = list(ast_analyzer.compare(ast_versions))
    cst_changes = list(cst_analyzer.compare(cst_versions))

    with tempfile.TemporaryDirectory() as temporary:
        output = Path(temporary)
        ast_output, cst_output = output / 'ast', output / 'libcst'
        ast_output.mkdir()
        cst_output.mkdir()
        ast_analyzer.write_csv(ast_output / 'signatures.csv', ast_analyzer.SIGNATURE_COLUMNS, ast_signatures)
        ast_analyzer.write_csv(ast_output / 'api-diff.csv', ast_analyzer.DIFF_COLUMNS, ast_changes)
        cst_analyzer.write_csv(cst_output / 'signatures.csv', cst_analyzer.SIGNATURE_COLUMNS, cst_signatures)
        cst_analyzer.write_csv(cst_output / 'api-diff.csv', cst_analyzer.DIFF_COLUMNS, cst_changes)
        signatures_csv = {
            'ast_sha256': _sha256(ast_output / 'signatures.csv'),
            'libcst_sha256': _sha256(cst_output / 'signatures.csv'),
        }
        api_diff_csv = {
            'ast_sha256': _sha256(ast_output / 'api-diff.csv'),
            'libcst_sha256': _sha256(cst_output / 'api-diff.csv'),
        }
        signatures_csv['byte_equal'] = signatures_csv['ast_sha256'] == signatures_csv['libcst_sha256']
        api_diff_csv['byte_equal'] = api_diff_csv['ast_sha256'] == api_diff_csv['libcst_sha256']

    signature_comparison = _row_comparison(ast_signatures, cst_signatures)
    diff_comparison = _row_comparison(ast_changes, cst_changes)
    inputs = []
    for tag, path in sources:
        info = {'tag': tag, 'name': path.name, 'kind': 'directory' if path.is_dir() else 'archive'}
        if path.is_file():
            info.update(bytes=path.stat().st_size, sha256=_sha256(path))
        inputs.append(info)
    passed = (signature_comparison['equal'] and diff_comparison['equal']
              and signatures_csv['byte_equal'] and api_diff_csv['byte_equal'])
    return {
        'tool': 'verify_against_ast.py',
        'environment': {'python': platform.python_version(), 'libcst': importlib.metadata.version('libcst')},
        'baseline': 'compare_transforms.py',
        'scoped_classes': list(cst_analyzer.CLASSES),
        'inputs': inputs,
        'signature_rows': signature_comparison,
        'api_diff_rows': diff_comparison,
        'signatures_csv': signatures_csv,
        'api_diff_csv': api_diff_csv,
        'passed': passed,
    }


def parse_source(value):
    version, separator, path = value.partition('=')
    if not separator or not version.strip() or not path.strip():
        raise argparse.ArgumentTypeError('expected TAG=PATH')
    return version, Path(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=parse_source, metavar='TAG=PATH', action='append', required=True,
                        help='local checkout or GitHub source ZIP, given in comparison order')
    parser.add_argument('--output', type=Path, required=True, help='path to the JSON parity report')
    args = parser.parse_args(argv)
    if len(args.source) < 2 or len({tag for tag, _ in args.source}) != len(args.source):
        parser.error('provide at least two sources with distinct tags')
    report = build_report(args.source)
    encoded = json.dumps(report, indent=2, ensure_ascii=False) + '\n'
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w', encoding='utf-8', newline='\n') as stream:
        stream.write(encoded)
    print(f"AST: {report['signature_rows']['ast_rows']} signature rows, "
          f"{report['api_diff_rows']['ast_rows']} diff rows")
    print(f"LibCST: {report['signature_rows']['libcst_rows']} signature rows, "
          f"{report['api_diff_rows']['libcst_rows']} diff rows")
    print(f"signature rows equal: {report['signature_rows']['equal']}")
    print(f"api-diff rows equal: {report['api_diff_rows']['equal']}")
    print(f"signatures.csv byte-equal: {report['signatures_csv']['byte_equal']}")
    print(f"api-diff.csv byte-equal: {report['api_diff_csv']['byte_equal']}")
    print('PASS' if report['passed'] else 'FAIL')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
