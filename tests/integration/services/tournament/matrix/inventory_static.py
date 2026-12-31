"""
Inventory of the tournament system, read from the source tree (syntax
trees only, nothing is imported): modules, functions, classes, enums,
forms, settings keys, signals, protocol actions, metrics, permissions,
commands, timer tasks, templates, static files, and the places that
depend on time or chance or return an expected error (the names of
settings, signals and the like: `inventory_names`).

Every collector yields entries `(origin, key, value)`: `origin` is the
file the entry comes from (it decides which target file holds the
entry, see `inventory_scopes`), `key` names the entry, `value` carries
details (or `None`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import inventory_names as names


ROOT = Path(__file__).resolve().parents[5]
PACKAGE = ROOT / 'byceps' / 'services' / 'tournament'
COMMANDS = ROOT / 'byceps' / 'cli' / 'commands'

TIME_CALLS = frozenset({'utcnow', 'now', 'today'})
RANDOM_MODULES = frozenset({'random', 'secrets'})
RANDOM_FUNCTIONS = frozenset({'shuffle', 'token_urlsafe', 'choice'})

type Entry = tuple[str, str, Any]


@dataclass(frozen=True, kw_only=True)
class SourceFile:
    path: str  # relative to the repository root, with `/`
    tree: ast.Module


def source_files() -> list[SourceFile]:
    paths = sorted(PACKAGE.rglob('*.py')) + sorted(
        COMMANDS.glob('*tournament*.py')
    )
    return [
        SourceFile(
            path=path.relative_to(ROOT).as_posix(),
            tree=ast.parse(path.read_text(encoding='utf-8')),
        )
        for path in paths
    ]


def collect_static_entries() -> dict[str, list[Entry]]:
    files = source_files()
    per_file = {
        'modules': _module,
        'functions': _functions,
        'classes': _classes,
        'enums': _enums,
        'forms': _forms,
        'settings_keys': names.settings_keys,
        'signals': names.signals,
        'metrics': names.metrics,
        'commands': names.commands,
        'timer_tasks': names.timer_tasks,
        'permissions': names.permissions,
        'time_sites': _time_sites,
        'random_sites': _random_sites,
        'err_returns': _err_returns,
    }
    entries = {
        section: [entry for source in files for entry in collect(source)]
        for section, collect in per_file.items()
    }
    entries['audit_actions'] = list(names.audit_actions(files))
    entries['templates'] = _package_files(lambda p: p.suffix == '.html')
    entries['static_files'] = _package_files(lambda p: 'static' in p.parts)
    return entries


def _package_files(matches) -> list[Entry]:
    paths = sorted(
        path.relative_to(ROOT).as_posix()
        for path in PACKAGE.rglob('*')
        if path.is_file() and matches(path)
    )
    return [(path, path, None) for path in paths]


def _module(source: SourceFile) -> Iterator[Entry]:
    yield source.path, source.path, None


# --- functions and classes --------------------------------------------


def _scoped_nodes(source: SourceFile) -> Iterator[tuple[str, ast.AST]]:
    """Every function and class with its qualified name."""
    stack: list[tuple[str, ast.AST]] = [('', source.tree)]
    while stack:
        prefix, node = stack.pop()
        for child in ast.iter_child_nodes(node):
            if isinstance(
                child, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef
            ):
                name = f'{prefix}{child.name}'
                yield name, child
                stack.append((name + '.', child))
            else:
                stack.append((prefix, child))


def _functions(source: SourceFile) -> Iterator[Entry]:
    for name, node in _scoped_nodes(source):
        if not isinstance(node, ast.ClassDef):
            yield source.path, f'{source.path}:{name}', None


def _classes(source: SourceFile) -> Iterator[Entry]:
    for name, node in _scoped_nodes(source):
        if isinstance(node, ast.ClassDef):
            yield source.path, f'{source.path}:{name}', None


def _function_of(source: SourceFile) -> dict[int, str]:
    """Map every line to the innermost function around it."""
    owner: dict[int, str] = {}
    for name, node in _scoped_nodes(source):
        if isinstance(node, ast.ClassDef):
            continue
        for line in range(node.lineno, (node.end_lineno or node.lineno) + 1):
            owner[line] = name  # inner functions come later and win
    return owner


def _calls_by_function(source: SourceFile, matches) -> Iterator[Entry]:
    owner = _function_of(source)
    for node in ast.walk(source.tree):
        if isinstance(node, ast.Call) and matches(node):
            where = owner.get(node.lineno, '<module>')
            yield source.path, f'{source.path}:{where}', None


def _time_sites(source: SourceFile) -> Iterator[Entry]:
    def is_time_call(call: ast.Call) -> bool:
        func = call.func
        return (
            isinstance(func, ast.Attribute)
            and func.attr in TIME_CALLS
            and ('date' in ast.unparse(func.value))
        )

    yield from _calls_by_function(source, is_time_call)


def _random_sites(source: SourceFile) -> Iterator[Entry]:
    def is_random_call(call: ast.Call) -> bool:
        func = call.func
        return isinstance(func, ast.Attribute) and (
            ast.unparse(func.value) in RANDOM_MODULES
            or func.attr in RANDOM_FUNCTIONS
        )

    yield from _calls_by_function(source, is_random_call)


def _err_returns(source: SourceFile) -> Iterator[Entry]:
    def is_err(call: ast.Call) -> bool:
        return isinstance(call.func, ast.Name) and call.func.id == 'Err'

    yield from _calls_by_function(source, is_err)


# --- enums and forms ----------------------------------------------------


def _class_assignments(node: ast.ClassDef) -> Iterator[tuple[str, ast.AST]]:
    for item in node.body:
        if isinstance(item, ast.Assign):
            for target in item.targets:
                if isinstance(target, ast.Name):
                    yield target.id, item.value
        elif isinstance(item, ast.AnnAssign) and isinstance(
            item.target, ast.Name
        ):
            yield item.target.id, item.value


def _top_classes(source: SourceFile) -> Iterator[ast.ClassDef]:
    for node in source.tree.body:
        if isinstance(node, ast.ClassDef):
            yield node


def _bases(node: ast.ClassDef) -> list[str]:
    return [ast.unparse(base) for base in node.bases]


def _enums(source: SourceFile) -> Iterator[Entry]:
    for node in _top_classes(source):
        if any(base.endswith('Enum') for base in _bases(node)):
            members = [name for name, _ in _class_assignments(node)]
            yield source.path, f'{source.path}:{node.name}', members


def _forms(source: SourceFile) -> Iterator[Entry]:
    for node in _top_classes(source):
        if not any(base.endswith('Form') for base in _bases(node)):
            continue
        fields = {
            name: _validators(value)
            for name, value in _class_assignments(node)
            if isinstance(value, ast.Call)
        }
        yield source.path, f'{source.path}:{node.name}', fields


def _validators(call: ast.Call) -> list[str]:
    for keyword in call.keywords:
        if keyword.arg == 'validators' and isinstance(
            keyword.value, ast.List | ast.Tuple
        ):
            return [_call_name(v) for v in keyword.value.elts]
    return []


def _call_name(node: ast.AST) -> str:
    target = node.func if isinstance(node, ast.Call) else node
    return ast.unparse(target)
