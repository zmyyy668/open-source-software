"""List archived experiments, restore a snapshot or build a fresh offline demo."""
import argparse
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from analyze import ROOT, dashboard, export, publish
from demo import PROJECTS
from storage import list_runs, load_run


def restore(db, run_id, dest):
    data = load_run(db, run_id)
    dest.mkdir(parents=True, exist_ok=False)
    export(data, dest)
    dashboard([data], dest)


def validate(samples):
    expected = {(name, rev, n) for name, rev in PROJECTS for n in (50, 100, 200)}
    actual = {(s['project'], s['head'], s['requested']) for s in samples}
    if actual != expected or len(samples) != len(expected):
        raise ValueError('样本版本、窗口或数量不匹配')
    for s in samples:
        label = f"{s['project']}/{s['requested']}"
        if s['errors'] or s['transitions'] != s['requested']:
            raise ValueError(label + ' 样本不完整')
        edits = {f['path']: 0 for f in s['files']}
        if not edits or len(edits) != len(s['files']):
            raise ValueError(label + ' 文件清单异常')
        for commit in s['active']:
            for path in set(commit['paths']):
                edits[path] += 1
        total = len(s['active'])
        for field in ('authors', 'months'):
            if sum(count for _, count in s[field]) != total:
                raise ValueError(label + ' 汇总不一致 ' + field)
        for f in s['files']:
            peak = max((fn['complexity'] for fn in f['items']), default=0)
            n = edits[f['path']]
            if (f['funcs'], f['peak'], f['edits'], f['score']) != (len(f['items']), peak, n, n*peak):
                raise ValueError(label + ' 文件指标不一致 ' + f['path'])


def build(dest):
    samples = json.loads((ROOT/'demo/data.json').read_text(encoding='utf8'))
    validate(samples)
    publish(samples, dest)
    db = dest/'qwerty.sqlite'
    for row in list_runs(db):
        data = load_run(db, row[0])
        if data not in samples:
            raise ValueError('输出数据库包含其他批次，请改用新目录')
    if len(list_runs(db)) != len(samples):
        raise ValueError('归档数量不匹配')


def check():
    with TemporaryDirectory() as tmp:
        dest = Path(tmp)
        build(dest)
        for src in dest.rglob('*'):
            if src.suffix not in ('.csv', '.html', '.json'):
                continue
            relative = src.relative_to(dest)
            if src.read_text(encoding='utf8') != (ROOT/'demo'/relative).read_text(encoding='utf8'):
                raise ValueError(f'演示文件过期或不一致 {relative}')
    print('PASS demo archive, metrics, CSV, JSON and HTML')


def main():
    parser = argparse.ArgumentParser(description='RepoLens 归档与集成检查')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('check')
    commands.add_parser('build').add_argument('dest', type=Path)
    commands.add_parser('list').add_argument('db', type=Path)
    item = commands.add_parser('restore')
    item.add_argument('db', type=Path)
    item.add_argument('id', type=int)
    item.add_argument('dest', type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'list':
            print('ID  项目  终点  目录  请求窗口  基线  实际窗口')
            for i, project, head, prefix, requested, base, size in list_runs(args.db):
                print(i, project, head[:12], prefix, requested, base[:12], size)
        elif args.command == 'restore':
            restore(args.db, args.id, args.dest)
        elif args.command == 'build':
            args.dest.mkdir(parents=True, exist_ok=False)
            build(args.dest)
        else:
            check()
    except (OSError, ValueError, sqlite3.Error, KeyError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
