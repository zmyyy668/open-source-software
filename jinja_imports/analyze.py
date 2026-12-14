"""Compare static imports in three pinned versions of Jinja."""

import argparse
import ast
import csv
import io
import json
import subprocess
import zipfile
from importlib.util import resolve_name
from pathlib import Path, PurePosixPath
from typing import NamedTuple


PACKAGE = "jinja2"
SOURCE_DIR = "src/jinja2"
REVISIONS = (
    ("3.0.3", "2a48dd898d72f1a119ee923996e70aa43da04ea4"),
    ("3.1.0", "84c0e2cf4e58655032930aeb200b979e3c6f5f32"),
    ("3.1.6", "15206881c006c79667fe5154fe80c01c65410679"),
)
TOP_LEVEL = "module_top_level"
TYPE_ONLY = "type_checking"
OTHER = "local_or_conditional"
IMPORT_NODES = (ast.Import, ast.ImportFrom)


class Import(NamedTuple):
    source: str
    target: str
    path: str
    line: int
    context: str


def read_modules(repo, commit):
    archive = subprocess.run(
        ["git", "-C", str(repo), "archive", "--format=zip", commit, SOURCE_DIR],
        check=True,
        capture_output=True,
    )
    modules = {}
    with zipfile.ZipFile(io.BytesIO(archive.stdout)) as source:
        for name in source.namelist():
            path = PurePosixPath(name)
            if path.suffix != ".py":
                continue
            parts = path.with_suffix("").parts[1:]
            if parts[-1] == "__init__":
                parts = parts[:-1]
            modules[".".join(parts)] = (name, source.read(name))
    return modules


def import_targets(node, package, modules):
    if isinstance(node, ast.Import):
        return {alias.name for alias in node.names if alias.name in modules}

    base = node.module or ""
    if node.level:
        try:
            base = resolve_name("." * node.level + base, package)
        except ImportError:
            return set()
    if base != PACKAGE and not base.startswith(PACKAGE + "."):
        return set()

    targets = set()
    for alias in node.names:
        child = base + "." + alias.name
        if child in modules:
            targets.add(child)
        elif node.module and base in modules:
            targets.add(base)
    return targets


def is_type_guard(statement, typing_modules, typing_flags):
    if not isinstance(statement, ast.If):
        return False
    match statement.test:
        case ast.Name(id=name):
            return name in typing_flags
        case ast.Attribute(value=ast.Name(id=name), attr="TYPE_CHECKING"):
            return name in typing_modules
    return False


def module_imports(module, path, source, modules):
    package = module if PurePosixPath(path).name == "__init__.py" else module.rpartition(".")[0]
    typing_modules, typing_flags = set(), set()
    imports = []

    def record(node, context):
        for target in sorted(import_targets(node, package, modules)):
            imports.append(Import(module, target, path, node.lineno, context))

    def record_nested(statement, context):
        for node in ast.walk(statement):
            if isinstance(node, IMPORT_NODES):
                record(node, context)

    for statement in ast.parse(source, filename=path).body:
        if isinstance(statement, ast.Import):
            typing_modules.update(alias.asname or alias.name for alias in statement.names
                                  if alias.name == "typing")
        elif isinstance(statement, ast.ImportFrom) and not statement.level and statement.module == "typing":
            typing_flags.update(alias.asname or alias.name for alias in statement.names
                                if alias.name == "TYPE_CHECKING")

        if isinstance(statement, IMPORT_NODES):
            record(statement, TOP_LEVEL)
        elif is_type_guard(statement, typing_modules, typing_flags):
            for child in statement.body:
                record_nested(child, TYPE_ONLY)
            for child in statement.orelse:
                record_nested(child, OTHER)
        else:
            record_nested(statement, OTHER)
    return sorted(imports, key=lambda item: (item.line, item.target, item.context))


def cyclic_components(modules, edges):
    outgoing = {module: set() for module in modules}
    for source, target in edges:
        outgoing[source].add(target)

    # With 25 modules, direct reachability keeps the cycle check simple to inspect.
    reachable = {}
    for module in sorted(outgoing):
        seen = {module}
        pending = [module]
        while pending:
            for target in outgoing[pending.pop()] - seen:
                seen.add(target)
                pending.append(target)
        reachable[module] = seen

    components = []
    remaining = set(outgoing)
    for module, seen in reachable.items():
        if module not in remaining:
            continue
        members = sorted(target for target in seen if module in reachable[target])
        remaining.difference_update(members)
        if len(members) > 1 or module in outgoing[module]:
            components.append(members)
    return components


def write_csv(path, columns, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def write_dot(path, version, modules, top, type_only):
    title = (
        f"Jinja {version} internal imports\\n"
        "Solid blue: module-level import | Dashed orange: edge added by TYPE_CHECKING"
    )
    lines = [
        "digraph jinja_imports {",
        f'  graph [rankdir=LR, bgcolor="#ffffff", pad=0.3, nodesep=0.28, ranksep=0.72,'
        f' fontname="Arial", fontsize=18, labelloc=t, label="{title}"];',
        '  node [shape=box, style="rounded,filled", fillcolor="#f1f5f9",'
        ' color="#94a3b8", fontcolor="#0f172a", fontname="Arial", fontsize=12];',
        '  edge [penwidth=1.1, arrowsize=0.65];',
    ]
    for module in sorted(modules):
        label = module.removeprefix(PACKAGE + ".")
        lines.append(f"  {json.dumps(module)} [label={json.dumps(label)}];")
    for source, target in sorted(top):
        lines.append(f'  {json.dumps(source)} -> {json.dumps(target)} [color="#2563a6"];')
    for source, target in sorted(type_only - top):
        lines.append(f"  {json.dumps(source)} -> {json.dumps(target)}"
                     ' [color="#b45309", style=dashed, constraint=false];')
    lines.append("}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def analyze(repo, out):
    import_rows, summary_rows, changes, cycle_rows = [], [], [], []
    previous = None
    for version, commit in REVISIONS:
        modules = read_modules(repo, commit)
        imports = [
            item
            for module, (path, source) in sorted(modules.items())
            for item in module_imports(module, path, source, modules)
        ]
        import_rows.extend((version, commit, *item) for item in imports)
        top = {(item.source, item.target) for item in imports if item.context == TOP_LEVEL}
        type_only = {(item.source, item.target) for item in imports if item.context == TYPE_ONLY}
        for graph, edges in ((TOP_LEVEL, top), ("with_type_checking", top | type_only)):
            components = cyclic_components(modules, edges)
            summary_rows.append((version, commit, graph, len(modules), len(edges), len(components),
                                 sum(map(len, components))))
            for number, members in enumerate(components, 1):
                cycle_rows.extend((version, graph, number, module) for module in members)

        current = {(item.source, item.target, item.context) for item in imports}
        if previous is not None:
            old_version, old = previous
            for action, edges in (("added", current - old), ("removed", old - current)):
                changes.extend((old_version, version, action, *edge) for edge in sorted(edges))
        previous = version, current

    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "imports.csv", ("version", "commit", *Import._fields), import_rows)
    write_csv(out / "summary.csv",
              ("version", "commit", "graph", "modules", "edges", "cyclic_components",
               "modules_in_cycles"), summary_rows)
    write_csv(out / "changes.csv",
              ("old_version", "new_version", "change", "source", "target", "context"), changes)
    write_csv(out / "cycles.csv", ("version", "graph", "component", "module"), cycle_rows)
    write_dot(out / "dependency.dot", version, modules, top, type_only)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path, help="local Jinja Git repository")
    parser.add_argument("--out", required=True, type=Path, help="output directory")
    args = parser.parse_args()
    try:
        analyze(args.repo, args.out)
    except subprocess.CalledProcessError as exc:
        parser.error(exc.stderr.decode("utf-8", errors="replace").strip() or str(exc))
    except (OSError, SyntaxError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
