"""
Inventory of the tournament system, read from the source tree: the
names of settings keys, signals, protocol actions, metrics, commands,
timer tasks and permissions, each with the file it comes from.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from .inventory_static import Entry, SourceFile


SETTINGS_MARKERS = ('settings',)


def _call_name(node: ast.AST) -> str:
    target = node.func if isinstance(node, ast.Call) else node
    return ast.unparse(target)


def _string_arg(call: ast.Call) -> str | None:
    if call.args and isinstance(call.args[0], ast.Constant):
        value = call.args[0].value
        return value if isinstance(value, str) else None
    return None


def settings_keys(source: SourceFile) -> Iterator[Entry]:
    for node in ast.walk(source.tree):
        base, key = _settings_access(node)
        if key is not None and any(m in base for m in SETTINGS_MARKERS):
            yield source.path, key, None


def _settings_access(node: ast.AST) -> tuple[str, str | None]:
    if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
        value = node.slice.value
        key = value if isinstance(value, str) else None
        return ast.unparse(node.value), key
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in {'get', 'pop', 'setdefault'}
    ):
        return ast.unparse(node.func.value), _string_arg(node)
    return '', None


def signals(source: SourceFile) -> Iterator[Entry]:
    for node in ast.walk(source.tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == 'signal'
            and ast.unparse(node.func.value).endswith('signals')
        ):
            name = _string_arg(node)
            if name is not None:
                yield source.path, name, None


def audit_actions(files: list[SourceFile]) -> Iterator[Entry]:
    """The `action` of every protocol entry. A conditional expression
    yields each of its string constants; an action handed in as a
    parameter yields the constants the callers pass (in any module); an
    action that cannot be resolved shows up as `<computed …>`, so it
    cannot slip by.
    """
    for source in files:
        for call, value in _keyword_values(
            source, 'append_audit_log', 'action'
        ):
            found = [(source.path, c) for c in _string_constants(value)]
            found = found or list(
                _forwarded_constants(files, source, call, value)
            )
            if not found:
                found = [
                    (source.path, f'<computed {source.path}:{call.lineno}>')
                ]
            for origin, action in found:
                yield origin, action, None


def _string_constants(node: ast.AST) -> list[str]:
    return [
        child.value
        for child in ast.walk(node)
        if isinstance(child, ast.Constant) and isinstance(child.value, str)
    ]


def _forwarded_constants(
    files: list[SourceFile], source: SourceFile, call: ast.Call, value: ast.AST
) -> Iterator[tuple[str, str]]:
    """Resolve an action handed in as a parameter of the surrounding
    function: the constants its callers pass."""
    if not isinstance(value, ast.Name):
        return
    function = _enclosing_function_with(source, call, value.id)
    if function is None:
        return
    names = [a.arg for a in function.args.posonlyargs + function.args.args]
    for caller in files:
        for argument in _arguments_for(caller, function.name, names, value.id):
            for constant in _string_constants(argument):
                yield caller.path, constant


def _enclosing_function_with(
    source: SourceFile, call: ast.Call, parameter: str
) -> ast.FunctionDef | None:
    """The first function around the call that has the parameter."""
    for function in ast.walk(source.tree):
        if not isinstance(function, ast.FunctionDef) or not (
            function.lineno <= call.lineno <= (function.end_lineno or 0)
        ):
            continue
        args = function.args
        names = [a.arg for a in args.posonlyargs + args.args + args.kwonlyargs]
        if parameter in names:
            return function
    return None


def _arguments_for(
    source: SourceFile, function: str, names: list[str], parameter: str
) -> Iterator[ast.AST]:
    for node in ast.walk(source.tree):
        if not (
            isinstance(node, ast.Call)
            and _call_name(node).rsplit('.', 1)[-1] == function
        ):
            continue
        for keyword in node.keywords:
            if keyword.arg == parameter:
                yield _local_value(source, node, keyword.value)
        if parameter in names and names.index(parameter) < len(node.args):
            yield _local_value(source, node, node.args[names.index(parameter)])


def _local_value(source: SourceFile, call: ast.Call, argument: ast.AST):
    """A variable handed on stands for the values assigned to it in
    the function around the call."""
    if not isinstance(argument, ast.Name):
        return argument
    assigned = [
        node.value
        for function in ast.walk(source.tree)
        if isinstance(function, ast.FunctionDef)
        and function.lineno <= call.lineno <= (function.end_lineno or 0)
        for node in ast.walk(function)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == argument.id
            for target in node.targets
        )
    ]
    return ast.Tuple(elts=assigned, ctx=ast.Load()) if assigned else argument


def metrics(source: SourceFile) -> Iterator[Entry]:
    for node in ast.walk(source.tree):
        if isinstance(node, ast.Call) and _call_name(node) == 'Metric':
            name = _string_arg(node)
            if name is not None:
                yield source.path, name, None


def commands(source: SourceFile) -> Iterator[Entry]:
    if not source.path.startswith('byceps/cli/'):
        return
    for node in source.tree.body:
        if isinstance(node, ast.FunctionDef) and any(
            'command' in ast.unparse(d) for d in node.decorator_list
        ):
            yield source.path, node.name.replace('_', '-'), None


def timer_tasks(source: SourceFile) -> Iterator[Entry]:
    for _call, value in _keyword_values(source, 'TimerTask', 'run'):
        yield source.path, ast.unparse(value), None


def _keyword_values(
    source: SourceFile, func: str, arg: str
) -> Iterator[tuple[ast.Call, ast.AST]]:
    for node in ast.walk(source.tree):
        if isinstance(node, ast.Call) and _call_name(node).endswith(func):
            for keyword in node.keywords:
                if keyword.arg == arg:
                    yield node, keyword.value


def permissions(source: SourceFile) -> Iterator[Entry]:
    for node in ast.walk(source.tree):
        if not (
            isinstance(node, ast.Call)
            and _call_name(node) == 'register_permissions'
            and len(node.args) == 2
        ):
            continue
        group = ast.literal_eval(node.args[0])
        for item in getattr(node.args[1], 'elts', []):
            if isinstance(item, ast.Tuple) and item.elts:
                name = ast.literal_eval(item.elts[0])
                yield source.path, f'{group}.{name}', None
