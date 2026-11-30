"""Compare selected TorchVision v2 constructor signatures without importing them."""

import argparse
import ast
import csv
from io import BytesIO
import tokenize
from dataclasses import dataclass
from pathlib import Path
from zipfile import BadZipFile, ZipFile


PACKAGE = ('torchvision', 'transforms', 'v2')
CLASSES = (
    'CenterCrop', 'Pad', 'RandomAffine', 'RandomCrop', 'RandomHorizontalFlip',
    'RandomResizedCrop', 'RandomRotation', 'Resize',
)
SIGNATURE_COLUMNS = (
    'version', 'transform', 'parameter', 'kind', 'position', 'required',
    'default', 'constructor', 'source_path', 'source_line',
)
DIFF_COLUMNS = ('from_version', 'to_version', 'transform', 'parameter', 'change') + tuple(
    f'{side}_{name}' for side in ('before', 'after') for name in SIGNATURE_COLUMNS[3:]
)


class SourceError(ValueError):
    """A source file is missing or an AST binding cannot be resolved."""


class Sources:
    def __init__(self, path):
        self.path = path
        self.entries = {}
        self.modules = {}
        if path.is_dir():
            package_path = path.joinpath(*PACKAGE)
            for entry in package_path.rglob('*.py'):
                self.entries[entry.relative_to(path).as_posix()] = entry
        elif path.is_file():
            self.load_archive()
        if '/'.join((*PACKAGE, '__init__.py')) not in self.entries:
            raise SourceError(f'{path}: missing torchvision/transforms/v2/__init__.py')

    def load_archive(self):
        marker = '/'.join(PACKAGE) + '/'
        with ZipFile(self.path) as archive:
            for member in archive.namelist():
                offset = member.find(marker)
                if offset == -1 or not member.endswith('.py'):
                    continue
                if offset and member[offset - 1] != '/':
                    continue
                name = member[offset:]
                if name in self.entries:
                    raise SourceError(f'{self.path}: archive contains multiple trees for {name}')
                self.entries[name] = archive.read(member)

    def module(self, name):
        if name not in self.modules:
            stem = '/'.join(name)
            for candidate in (f'{stem}/__init__.py', f'{stem}.py'):
                if candidate not in self.entries:
                    continue
                entry = self.entries[candidate]
                if isinstance(entry, bytes):
                    encoding, _ = tokenize.detect_encoding(BytesIO(entry).readline)
                    code = entry.decode(encoding)
                else:
                    with tokenize.open(entry) as stream:
                        code = stream.read()
                self.modules[name] = (candidate, ast.parse(code, filename=candidate))
                break
            else:
                raise SourceError(f'{self.path}: module {".".join(name)} is outside the source set or missing')
        return self.modules[name]

    def resolve(self, module, name, visited=frozenset()):
        key = module, name
        if key in visited:
            raise SourceError(f'{self.path}: cyclic import for {name}')
        source_path, tree = self.module(module)
        for node in reversed(tree.body):
            if isinstance(node, ast.ClassDef) and node.name == name:
                return module, source_path, node
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Name):
                if any(isinstance(target, ast.Name) and target.id == name for target in node.targets):
                    return self.resolve(module, node.value.id, visited | {key})
            if not isinstance(node, ast.ImportFrom):
                continue
            for alias in node.names:
                if (alias.asname or alias.name) != name:
                    continue
                package = module if source_path.endswith('/__init__.py') else module[:-1]
                prefix = package[:len(package) + 1 - node.level] if node.level else ()
                suffix = tuple(node.module.split('.')) if node.module else ()
                binding = self.resolve(prefix + suffix, alias.name, visited | {key})
                if binding is None:
                    raise SourceError(f'{self.path}: unresolved re-export {name} in {source_path}')
                return binding
        return None

    def constructor(self, binding, visited=frozenset()):
        module, source_path, class_node = binding
        key = module, class_node.name
        if key in visited:
            raise SourceError(f'{self.path}: cyclic inheritance for {class_node.name}')
        for node in reversed(class_node.body):
            if isinstance(node, ast.FunctionDef) and node.name == '__init__':
                return class_node.name, source_path, node
        if len(class_node.bases) != 1 or not isinstance(class_node.bases[0], ast.Name):
            raise SourceError(f'{self.path}: unsupported inherited constructor for {class_node.name}')
        base = self.resolve(module, class_node.bases[0].id)
        if base is None:
            raise SourceError(f'{self.path}: cannot resolve base of {class_node.name}')
        return self.constructor(base, visited | {key})


@dataclass(frozen=True)
class Parameter:
    name: str
    kind: str
    position: int
    required: bool
    default: str


@dataclass(frozen=True)
class Signature:
    constructor: str
    source_path: str
    source_line: int
    parameters: tuple[Parameter, ...]


def parameters(arguments):
    positional = arguments.posonlyargs + arguments.args
    defaults = [None] * (len(positional) - len(arguments.defaults)) + arguments.defaults
    slots = []
    for index, (argument, default) in enumerate(zip(positional, defaults)):
        if index == 0:  # The receiver is passed by Python even if it is not named self.
            continue
        kind = 'positional_only' if index < len(arguments.posonlyargs) else 'positional_or_keyword'
        slots.append((argument, kind, default))
    if arguments.vararg:
        slots.append((arguments.vararg, 'var_positional', None))
    slots.extend((arg, 'keyword_only', value) for arg, value in zip(arguments.kwonlyargs, arguments.kw_defaults))
    if arguments.kwarg:
        slots.append((arguments.kwarg, 'var_keyword', None))
    return tuple(
        Parameter(arg.arg, kind, index, value is None and not kind.startswith('var_'),
                  '' if value is None else ast.unparse(value))
        for index, (arg, kind, value) in enumerate(slots, 1)
    )


def analyze(path, names):
    sources = Sources(path)
    signatures = {}
    for name in names:
        binding = sources.resolve(PACKAGE, name)
        if binding is None:
            continue
        constructor, source_path, node = sources.constructor(binding)
        signatures[name] = Signature(constructor, source_path, node.lineno, parameters(node.args))
    return signatures


def details(signature, parameter=None):
    values = ('', '', '', '') if parameter is None else (
        parameter.kind, parameter.position, str(parameter.required).lower(), parameter.default,
    )
    location = ('', '', '') if signature is None else (
        signature.constructor, signature.source_path, signature.source_line,
    )
    return values + location


def inventory(versions):
    for version, signatures in versions:
        for name, signature in signatures.items():
            if not signature.parameters:
                yield (version, name, '', *details(signature))
            for parameter in signature.parameters:
                yield (version, name, parameter.name, *details(signature, parameter))


def compare(versions):
    for (old_version, old), (new_version, new) in zip(versions, versions[1:]):
        for name in sorted(old.keys() | new.keys()):
            before, after = old.get(name), new.get(name)
            prefix = (old_version, new_version, name)
            if before is None or after is None:
                change = 'class_added' if before is None else 'class_removed'
                yield (*prefix, '', change, *details(before), *details(after))
                continue
            previous = {parameter.name: parameter for parameter in before.parameters}
            current = {parameter.name: parameter for parameter in after.parameters}
            common = previous.keys() & current.keys()
            old_order = {key: rank for rank, key in enumerate(key for key in previous if key in common)}
            new_order = {key: rank for rank, key in enumerate(key for key in current if key in common)}
            for key in dict.fromkeys((*previous, *current)):
                left, right = previous.get(key), current.get(key)
                if left is None:
                    changes = ['parameter_added']
                elif right is None:
                    changes = ['parameter_removed']
                else:
                    changes = [label for field, label in (
                        ('kind', 'kind_changed'), ('required', 'required_changed'),
                        ('default', 'default_changed'),
                    ) if getattr(left, field) != getattr(right, field)]
                    if old_order[key] != new_order[key]:
                        changes.append('order_changed')
                for change in changes:
                    yield (*prefix, key, change, *details(before, left), *details(after, right))


def write_csv(path, columns, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(columns)
        writer.writerows(rows)


def parse_source(value):
    version, separator, path = value.partition('=')
    if not separator or not version.strip() or not path.strip():
        raise argparse.ArgumentTypeError('expected TAG=PATH')
    return version, Path(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=parse_source, metavar='TAG=PATH', action='append', required=True,
                        help='local checkout or GitHub source ZIP, given in comparison order')
    parser.add_argument('--out-dir', type=Path, default=Path('evidence'))
    args = parser.parse_args(argv)
    if len(args.source) < 2 or len({tag for tag, _ in args.source}) != len(args.source):
        parser.error('provide at least two sources with distinct tags')
    try:
        versions = [(tag, analyze(path, CLASSES)) for tag, path in args.source]
        if not all(signatures for _, signatures in versions):
            raise SourceError('at least one source has no analyzable classes in the scoped public API')
        args.out_dir.mkdir(parents=True, exist_ok=True)
        signatures = list(inventory(versions))
        changes = list(compare(versions))
        write_csv(args.out_dir / 'signatures.csv', SIGNATURE_COLUMNS, signatures)
        write_csv(args.out_dir / 'api-diff.csv', DIFF_COLUMNS, changes)
    except (OSError, BadZipFile, SourceError, SyntaxError) as error:
        parser.exit(1, f'error: {error}\n')
    print(f'{len(versions)} versions, {len(signatures)} signature rows, {len(changes)} changes')


if __name__ == '__main__':
    main()
