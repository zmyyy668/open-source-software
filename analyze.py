"""RepoLens CLI and archival exports."""
import argparse
import csv
import json
from storage import save_batch
from pathlib import Path
from sources import source
from metrics import definitions, snapshot, summarize

ROOT = Path(__file__).resolve().parent


def functions(source):
    return [(f['name'], f['line'], f['complexity']) for f in definitions(source)]


def safe_cell(value):
    if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')):
        return "'" + value
    return value


def export(data, out):
    out.mkdir(parents=True, exist_ok=True)
    def table(name, fields, records):
        with (out/(name+'.csv')).open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(fields.split())
            for record in records:
                writer.writerow(safe_cell(record[k]) for k in fields.split())
    table('files', 'path edits funcs peak score lines', data['files'])
    table('functions', 'path name line complexity qualified lines',
          (dict(fn, path=f['path']) for f in data['files'] for fn in f['items']))
    table('sample', 'head base transitions prefix requested rho', [data])
    table('months', 'month commits', (dict(month=m, commits=n) for m,n in data['months']))
    table('authors', 'author commits', (dict(author=a, commits=n) for a,n in data['authors']))
    table('pairs', 'left right count cosine', data['pairs'])
    table('errors', 'path reason', data['errors'])


def archive(data, root):
    save_batch([data], root)


def dashboard(samples, out):
    payload = json.dumps(samples, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    template = (ROOT/'view.html').read_text(encoding='utf8')
    html = template.replace('/*STYLE*/', (ROOT/'style.css').read_text(encoding='utf8'))
    html = html.replace('/*SCRIPT*/', (ROOT/'view.js').read_text(encoding='utf8'))
    (out/'index.html').write_text(html.replace('/*DATA*/', payload), encoding='utf8')
    (out/'data.json').write_text(payload, encoding='utf8')


def experiment(repo, prefix, limits, project, rev='HEAD'):
    if not limits or min(limits) < 1:
        raise ValueError('窗口必须为正整数')
    snap = snapshot(repo, prefix, max(limits), rev)
    return [dict(summarize(snap,n), project=project, prefix=prefix)
            for n in sorted(set(limits), reverse=True)]


def publish(samples, out):
    save_batch(samples, out)
    for d in samples:
        folder = out/d['project']/str(d['requested']) if len(samples)>1 else out
        export(d, folder)
        print(d['project'], d['requested'], d['transitions'], len(d['active']), d['rho'],
              [(f['path'], f['score']) for f in d['files'][:5]])
    dashboard(samples, out)


def analyze(repo, prefix, limit, out):
    data = experiment(repo, prefix, [limit], Path(repo).resolve().name)[0]
    archive(data, out)
    export(data, out)
    return [tuple(r[k] for k in ('path','edits','funcs','peak','score')) for r in data['files']]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='分析本地 Python Git 仓库')
    parser.add_argument('repo')
    parser.add_argument('--prefix', default='.')
    parser.add_argument('--limit', type=int, nargs='+', default=[200,100,50])
    parser.add_argument('--rev', default='HEAD')
    parser.add_argument('--out', type=Path, default=Path('report'))
    args = parser.parse_args()
    if min(args.limit) < 1:
        parser.error('窗口必须是正整数')
    with source(args.repo, max(args.limit)) as (path, name):
        publish(experiment(path, args.prefix, args.limit, name, args.rev), args.out)


