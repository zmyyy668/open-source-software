"""Read Git objects without checking out or executing project code."""
import ast
import subprocess
from collections import Counter
from itertools import combinations
from statistics import correlation
from math import sqrt


def definitions(source):
    kinds = (ast.FunctionDef, ast.AsyncFunctionDef)
    decisions = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp, ast.ExceptHandler)

    def visit(node, scope):
        if isinstance(node, kinds):
            score = 1
            stack = node.body.copy()
            while stack:
                child = stack.pop()
                if isinstance(child, (*kinds, ast.ClassDef, ast.Lambda)):
                    continue
                score += isinstance(child, decisions)
                if isinstance(child, ast.BoolOp):
                    score += len(child.values) - 1
                stack.extend(ast.iter_child_nodes(child))
            yield dict(name=node.name, line=node.lineno, complexity=score,
                       qualified=scope+node.name, lines=node.end_lineno-node.lineno+1)
        if isinstance(node, (*kinds, ast.ClassDef)):
            scope += node.name + '.'
        for child in ast.iter_child_nodes(node):
            yield from visit(child, scope)
    return list(visit(ast.parse(source), ''))


def snapshot(repo, prefix, limit, rev='HEAD'):
    def git(*args):
        return subprocess.check_output(['git', '--literal-pathspecs', '-C', repo, *args])

    head = git('rev-parse', '--verify', '--end-of-options', rev+'^{commit}').decode().strip()
    ids = git('rev-list', '--first-parent', f'--max-count={limit+1}', head).decode().split()
    raw = git('log', '--first-parent', '--diff-merges=first-parent', '--no-renames',
              '--format=@@@%H%x00%cs%x00%an', '--name-only', '-z', ids[-1]+'..'+head)
    commits = []
    tokens = iter(raw.decode('utf8', 'replace').split('\0'))
    for field in tokens:
        if field.startswith('@@@') and len(commits) < len(ids)-1 and field[3:] == ids[len(commits)]:
            commits.append(dict(sha=field[3:], date=next(tokens), author=next(tokens), paths=[]))
        elif field and commits:
            commits[-1]['paths'].append(field.removeprefix('\n') if not commits[-1]['paths'] else field)
    if len(commits) != len(ids)-1:
        raise ValueError('主线提交数量不匹配，请检查仓库历史')
    files, errors = {}, []
    for entry in git('ls-tree', '-rz', head, '--', prefix).split(b'\0'):
        if not entry.endswith(b'.py') or not entry.startswith(b'100'):
            continue
        meta, raw_path = entry.split(b'\t', 1)
        path = raw_path.decode()
        source = git('cat-file', 'blob', meta.split()[-1].decode())
        try:
            items = definitions(source)
        except (SyntaxError, ValueError, RecursionError) as exc:
            errors.append(dict(path=path, reason=str(exc)))
            continue
        files[path] = dict(path=path, funcs=len(items), lines=len(source.splitlines()),
                           peak=max((f['complexity'] for f in items), default=0), items=items)
    if not files:
        raise ValueError(f'{prefix} 下没有可解析的 Python 文件')
    for commit in commits:
        commit['paths'] = sorted(set(commit['paths']).intersection(files))
    return ids, commits, files, errors


def ranks(values):
    counts = Counter(values)
    positions = {}
    start = 1
    for value in sorted(counts):
        positions[value] = start+(counts[value]-1)/2
        start += counts[value]
    return [positions[v] for v in values]


def summarize(snap, limit):
    ids, commits, files, errors = snap
    selected = commits[:limit]
    edits, authors, months, pairs = Counter(), Counter(), Counter(), Counter()
    active = []
    for commit in selected:
        paths = commit['paths']
        months[commit['date'][:7]] += int(bool(paths))
        if paths:
            active.append(commit)
            edits.update(paths)
            authors[commit['author']] += 1
            pairs.update(combinations(paths, 2))
    if months:
        year, month = map(int, min(months).split('-'))
        end = max(months)
        while (key := f'{year:04d}-{month:02d}') < end:
            months.setdefault(key, 0)
            year, month = year + month//12, month%12 + 1
    rows = [dict(f, edits=edits[p], score=edits[p]*f['peak']) for p, f in files.items()]
    rows.sort(key=lambda r: (-r['score'], r['path']))
    x, y = [ranks([r[k] for r in rows]) for k in ('edits', 'peak')]
    rho = round(correlation(x, y), 4) if len(set(x)) > 1 and len(set(y)) > 1 else None
    links = [dict(left=a, right=b, count=n, cosine=round(n/sqrt(edits[a]*edits[b]), 3))
             for (a, b), n in pairs.most_common(20)]
    return dict(head=ids[0], base=ids[len(selected)], transitions=len(selected), requested=limit,
                files=rows, errors=errors, active=active, months=sorted(months.items()),
                authors=authors.most_common(), pairs=links, rho=rho)

