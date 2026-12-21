"""LibCST implementation of the scoped TorchVision v2 constructor analyzer.

The command-line interface and CSV schemas intentionally match the existing
AST analyzer.  No TorchVision module is imported or executed: only Python
source text inside ``torchvision/transforms/v2`` is parsed.
"""

import argparse
import csv
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import tokenize
from zipfile import BadZipFile, ZipFile

import libcst as cst
from libcst.metadata import MetadataWrapper, PositionProvider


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
    """A source file is missing or a CST binding cannot be resolved."""


def _dotted_name(node):
    if isinstance(node, cst.Name):
        return node.value
    if isinstance(node, cst.Attribute):
        prefix = _dotted_name(node.value)
        if prefix is not None:
            return f'{prefix}.{node.attr.value}'
    return None


def _top_level_nodes(tree):
    """Yield top-level classes and simple statements in source order."""
    for statement in tree.body:
        if isinstance(statement, cst.SimpleStatementLine):
            yield from statement.body
        elif isinstance(statement, cst.ClassDef):
            yield statement


class Sources:
    """Read a checkout or release ZIP and resolve bindings with LibCST."""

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
                tree = cst.parse_module(code)
                wrapper = MetadataWrapper(tree)
                positions = wrapper.resolve(PositionProvider)
                self.modules[name] = (candidate, wrapper.module, positions)
                break
            else:
                raise SourceError(f'{self.path}: module {".".join(name)} is outside the source set or missing')
        return self.modules[name]

    def resolve(self, module, name, visited=frozenset()):
        key = module, name
        if key in visited:
            raise SourceError(f'{self.path}: cyclic import for {name}')
        source_path, tree, _ = self.module(module)
        for node in reversed(list(_top_level_nodes(tree))):
            if isinstance(node, cst.ClassDef) and node.name.value == name:
                return module, source_path, node
            if isinstance(node, cst.Assign) and isinstance(node.value, cst.Name):
                if any(isinstance(target.target, cst.Name) and target.target.value == name
                       for target in node.targets):
                    return self.resolve(module, node.value.value, visited | {key})
            if not isinstance(node, cst.ImportFrom):
                continue
            for alias in node.names:
                imported_name = _dotted_name(alias.name)
                if imported_name is None:
                    continue
                if (alias.asname.name.value if alias.asname else imported_name) != name:
                    continue
                package = module if source_path.endswith('/__init__.py') else module[:-1]
                level = len(node.relative)
                prefix = package[:len(package) + 1 - level] if level else ()
                module_name = _dotted_name(node.module) if node.module is not None else None
                suffix = tuple(module_name.split('.')) if module_name else ()
                binding = self.resolve(prefix + suffix, imported_name, visited | {key})
                if binding is None:
                    raise SourceError(f'{self.path}: unresolved re-export {name} in {source_path}')
                return binding
        return None

    def constructor(self, binding, visited=frozenset()):
        module, source_path, class_node = binding
        key = module, class_node.name.value
        if key in visited:
            raise SourceError(f'{self.path}: cyclic inheritance for {class_node.name.value}')
        for node in reversed(class_node.body.body):
            if (isinstance(node, cst.FunctionDef) and node.asynchronous is None
                    and node.name.value == '__init__'):
                return class_node.name.value, source_path, node
        if len(class_node.bases) != 1 or not isinstance(class_node.bases[0].value, cst.Name):
            raise SourceError(f'{self.path}: unsupported inherited constructor for {class_node.name.value}')
        base = self.resolve(module, class_node.bases[0].value.value)
        if base is None:
            raise SourceError(f'{self.path}: cannot resolve base of {class_node.name.value}')
        return self.constructor(base, visited | {key})

    def definition_line(self, node):
        for _, _, positions in self.modules.values():
            if node in positions:
                # FunctionDef's range can include decorators; the name is on
                # the same line as ``def`` and matches ast.FunctionDef.lineno.
                return positions[node.name].start.line
        raise SourceError(f'{self.path}: cannot locate constructor source line')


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


_BINARY_OPERATORS = {
    cst.Add: '+', cst.Subtract: '-', cst.Multiply: '*', cst.Divide: '/',
    cst.FloorDivide: '//', cst.Modulo: '%', cst.Power: '**', cst.LeftShift: '<<',
    cst.RightShift: '>>', cst.BitOr: '|', cst.BitAnd: '&', cst.BitXor: '^',
    cst.MatrixMultiply: '@',
}
_UNARY_OPERATORS = {cst.Plus: '+', cst.Minus: '-', cst.BitInvert: '~'}
_COMPARISON_OPERATORS = {
    cst.LessThan: '<', cst.LessThanEqual: '<=', cst.GreaterThan: '>',
    cst.GreaterThanEqual: '>=', cst.Equal: '==', cst.NotEqual: '!=',
    cst.In: 'in', cst.NotIn: 'not in', cst.Is: 'is', cst.IsNot: 'is not',
}


def _compact_code(node):
    return cst.Module([]).code_for_node(node).strip()


def _element_source(element):
    if isinstance(element, cst.StarredElement):
        return '*' + _render_expression(element.value)
    return _render_expression(element.value)


def _subscript_slice(node):
    if isinstance(node, cst.Index):
        prefix = '*' if node.star == '*' else ''
        return prefix + _render_expression(node.value)
    if isinstance(node, cst.Slice):
        lower = '' if node.lower is None else _render_expression(node.lower)
        upper = '' if node.upper is None else _render_expression(node.upper)
        source = f'{lower}:{upper}'
        if node.step is not None:
            source += ':' + _render_expression(node.step)
        return source
    return _compact_code(node)


def _render_core(node):
    if isinstance(node, cst.Name):
        return node.value
    if isinstance(node, cst.Ellipsis):
        return '...'
    if isinstance(node, (cst.Integer, cst.Float, cst.Imaginary, cst.SimpleString, cst.ConcatenatedString)):
        try:
            return repr(node.evaluated_value)
        except (AttributeError, ValueError):
            return _compact_code(node)
    if isinstance(node, cst.Attribute):
        return f'{_render_expression(node.value)}.{node.attr.value}'
    if isinstance(node, cst.UnaryOperation):
        operand = _render_expression(node.expression)
        if isinstance(node.operator, cst.Not):
            return f'not {operand}'
        return f'{_UNARY_OPERATORS.get(type(node.operator), "")}{operand}'
    if isinstance(node, cst.BinaryOperation):
        operator = _BINARY_OPERATORS.get(type(node.operator), '')
        return f'{_render_expression(node.left)} {operator} {_render_expression(node.right)}'
    if isinstance(node, cst.BooleanOperation):
        operator = 'and' if isinstance(node.operator, cst.And) else 'or'
        return f'{_render_expression(node.left)} {operator} {_render_expression(node.right)}'
    if isinstance(node, cst.Comparison):
        parts = [_render_expression(node.left)]
        for target in node.comparisons:
            parts.append(_COMPARISON_OPERATORS.get(type(target.operator), ''))
            parts.append(_render_expression(target.comparator))
        return ' '.join(parts)
    if isinstance(node, cst.IfExp):
        return (f'{_render_expression(node.body)} if {_render_expression(node.test)} '
                f'else {_render_expression(node.orelse)}')
    if isinstance(node, cst.List):
        return '[' + ', '.join(_element_source(element) for element in node.elements) + ']'
    if isinstance(node, cst.Set):
        return '{' + ', '.join(_element_source(element) for element in node.elements) + '}'
    if isinstance(node, cst.Dict):
        parts = []
        for element in node.elements:
            if isinstance(element, cst.DictElement) and element.key is not None:
                parts.append(f'{_render_expression(element.key)}: {_render_expression(element.value)}')
            elif isinstance(element, cst.StarredElement):
                parts.append('**' + _render_expression(element.value))
            else:
                parts.append(_compact_code(element))
        return '{' + ', '.join(parts) + '}'
    if isinstance(node, cst.Call):
        positional, starred, keywords, unpacked = [], [], [], []
        for argument in node.args:
            if argument.star == '**':
                unpacked.append('**' + _render_expression(argument.value))
            elif argument.star == '*':
                starred.append('*' + _render_expression(argument.value))
            elif argument.keyword is not None:
                keywords.append(f'{argument.keyword.value}={_render_expression(argument.value)}')
            else:
                positional.append(_render_expression(argument.value))
        return f'{_render_expression(node.func)}({", ".join(positional + starred + keywords + unpacked)})'
    if isinstance(node, cst.Subscript):
        slices = ', '.join(_subscript_slice(element.slice) for element in node.slice)
        return f'{_render_expression(node.value)}[{slices}]'
    if isinstance(node, cst.NamedExpr):
        return f'({_render_expression(node.target)} := {_render_expression(node.value)})'
    # Exotic defaults keep their source spelling.  The evidence comparison
    # records the exact coverage of the canonical renderer above.
    return _compact_code(node)


def _render_expression(node):
    """Render an expression in a stable, AST-unparser-compatible style."""
    if isinstance(node, cst.Tuple):
        inner = ', '.join(_element_source(element) for element in node.elements)
        if len(node.elements) == 1:
            inner += ','
        return f'({inner})'
    rendered = _render_core(node)
    return f'({rendered})' if getattr(node, 'lpar', ()) else rendered


def parameters(arguments):
    slots = []
    positional = [*arguments.posonly_params, *arguments.params]
    for index, argument in enumerate(positional):
        if index == 0:  # The receiver is passed by Python even if it is not named self.
            continue
        kind = 'positional_only' if index < len(arguments.posonly_params) else 'positional_or_keyword'
        slots.append((argument, kind))
    if isinstance(arguments.star_arg, cst.Param):
        slots.append((arguments.star_arg, 'var_positional'))
    slots.extend((argument, 'keyword_only') for argument in arguments.kwonly_params)
    if isinstance(arguments.star_kwarg, cst.Param):
        slots.append((arguments.star_kwarg, 'var_keyword'))
    return tuple(
        Parameter(argument.name.value, kind, index,
                  argument.default is None and not kind.startswith('var_'),
                  '' if argument.default is None else _render_expression(argument.default))
        for index, (argument, kind) in enumerate(slots, 1)
    )


def analyze(path, names):
    sources = Sources(path)
    signatures = {}
    for name in names:
        binding = sources.resolve(PACKAGE, name)
        if binding is None:
            continue
        constructor, source_path, node = sources.constructor(binding)
        source_line = sources.definition_line(node)
        signatures[name] = Signature(constructor, source_path, source_line, parameters(node.params))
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
    except (OSError, BadZipFile, SourceError, SyntaxError, cst.ParserSyntaxError) as error:
        parser.exit(1, f'error: {error}\n')
    print(f'{len(versions)} versions, {len(signatures)} signature rows, {len(changes)} changes')


if __name__ == '__main__':
    main()
