"""
Follow a clock value of a time site into the functions it is handed
to, to tell the sites that only stamp a stored `…_at` value from those
that feed a comparison (proof N14).

`time_sites.py` stops at the function that reads the clock: a value
passed on as a positional argument counts as a comparison. Here the
value is followed into the called function (resolved statically
within `byceps/`, up to `MAX_DEPTH` calls deep): it is a timestamp if
every use, there and in the functions it is passed on to, is a
keyword argument, an attribute or a constructor parameter named
`…_at`. Every other use – a comparison, arithmetic, a return, a call
that cannot be resolved – keeps the site a comparison.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import ast
from functools import cache
from pathlib import Path

from .inventory_static import ROOT
from .time_sites import (
    _assigned_name,
    _is_clock_read,
    _link_parents,
    _owner,
    _qualified_name,
    COMPARISON,
    STAMP_SUFFIX,
    TIMESTAMP,
)


MAX_DEPTH = 4
PACKAGE = 'byceps'


def classify(site: str) -> str:
    """`comparison` or `timestamp` for `path:function`, following the
    clock value into called functions."""
    path, function = site.split(':', 1)
    module = _module(path)
    kinds = [
        _kind(module, call)
        for call in _clock_reads(module)
        if _qualified_name(_owner(call)) == function
    ]
    if not kinds:
        return COMPARISON
    return COMPARISON if COMPARISON in kinds else TIMESTAMP


# --- modules ------------------------------------------------------------


class _Module:
    def __init__(self, path: str) -> None:
        self.path = path
        self.tree = ast.parse((ROOT / path).read_text(encoding='utf-8'))
        _link_parents(self.tree)
        self.functions = {
            node.name: node
            for node in self.tree.body
            if isinstance(node, ast.FunctionDef | ast.ClassDef)
        }
        self.imports = _imports(self.tree, path)


@cache
def _module(path: str) -> _Module:
    return _Module(path)


def _imports(tree: ast.Module, path: str) -> dict[str, tuple[str, str | None]]:
    """Local name → (module, name in it or `None` for a module)."""
    names: dict[str, tuple[str, str | None]] = {}
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            origin = _absolute(path, node.module, node.level)
            for alias in node.names:
                local = alias.asname or alias.name
                names[local] = (origin, alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                names[alias.asname or alias.name] = (alias.name, None)
    return names


def _absolute(path: str, module: str | None, level: int) -> str:
    """The absolute name of a (relative) import in the module at
    `path`."""
    if level == 0:
        return module or ''
    package = path.removesuffix('.py').split('/')[:-level]
    return '.'.join([*package, *([module] if module else [])])


def _path_of(module_name: str) -> str | None:
    if not module_name.startswith(PACKAGE + '.'):
        return None
    base = Path(*module_name.split('.'))
    for candidate in (base.with_suffix('.py'), base / '__init__.py'):
        if (ROOT / candidate).is_file():
            return candidate.as_posix()
    return None


def _clock_reads(module: _Module) -> list[ast.Call]:
    return [
        node
        for node in ast.walk(module.tree)
        if isinstance(node, ast.Call) and _is_clock_read(node)
    ]


# --- uses -----------------------------------------------------------------


def _kind(module: _Module, call: ast.Call) -> str:
    value = _value_of(call)
    owner = _owner(call)
    return TIMESTAMP if _is_stamp(module, value, owner, 0) else COMPARISON


def _value_of(node: ast.AST) -> ast.AST:
    """The expression that carries the clock value: through
    `….replace(…)`, `….isoformat()` and a conditional default
    (`x if … else now()`)."""
    current = node
    while True:
        parent = getattr(current, 'parent', None)
        grand = getattr(parent, 'parent', None)
        if (
            isinstance(parent, ast.Attribute)
            and isinstance(grand, ast.Call)
            and grand.func is parent
            and parent.attr in {'replace', 'isoformat'}
        ):
            current = grand
        elif isinstance(parent, ast.IfExp) and current is not parent.test:
            current = parent
        else:
            return current


def _is_stamp(module, value: ast.AST, owner, depth: int) -> bool:
    parent = getattr(value, 'parent', None)
    if isinstance(parent, ast.keyword):
        if (parent.arg or '').endswith(STAMP_SUFFIX):
            return True
        return _passed_on(module, parent.parent, parent.arg, depth)
    if isinstance(parent, ast.Call) and value in parent.args:
        return _passed_on(module, parent, parent.args.index(value), depth)
    if isinstance(parent, ast.Assign) and parent.value is value:
        return _assigned_is_stamp(module, parent, owner, depth)
    return False


def _assigned_is_stamp(module, assign: ast.Assign, owner, depth) -> bool:
    if all(_is_stamp_target(target) for target in assign.targets):
        return True
    name = _assigned_name(assign.value)
    if name is None or owner is None:
        return False
    uses = [
        node
        for node in ast.walk(owner)
        if isinstance(node, ast.Name)
        and node.id == name
        and isinstance(node.ctx, ast.Load)
    ]
    return bool(uses) and all(
        _is_stamp(module, use, owner, depth) for use in uses
    )


def _is_stamp_target(target: ast.AST) -> bool:
    """`x.…_at = …` or `x['…_at'] = …`."""
    if isinstance(target, ast.Attribute):
        return target.attr.endswith(STAMP_SUFFIX)
    if isinstance(target, ast.Subscript):
        key = target.slice
        return (
            isinstance(key, ast.Constant)
            and isinstance(key.value, str)
            and key.value.endswith(STAMP_SUFFIX)
        )
    return False


def _passed_on(module, call: ast.Call, slot, depth: int) -> bool:
    """Whether the parameter that receives the value (by position or
    name) is used as a timestamp only in the called function."""
    if depth >= MAX_DEPTH:
        return False
    target = _resolve(module, call.func)
    if target is None:
        return False
    callee_module, function = target
    if isinstance(function, ast.ClassDef):
        function = _constructor(callee_module, function)
        if function is None:
            return False
        slot = slot + 1 if isinstance(slot, int) else slot  # `self`
    parameter = _parameter(function, slot)
    if parameter is None:
        return False
    uses = [
        node
        for node in ast.walk(function)
        if isinstance(node, ast.Name)
        and node.id == parameter
        and isinstance(node.ctx, ast.Load)
    ]
    return bool(uses) and all(
        _is_stamp(callee_module, use, function, depth + 1) for use in uses
    )


def _resolve(module: _Module, func: ast.AST):
    """(module, function or class node) of a call target, if it is
    defined at module level in a module of the package."""
    if isinstance(func, ast.Name):
        if func.id in module.functions:
            return module, module.functions[func.id]
        origin = module.imports.get(func.id)
        if origin is None or origin[1] is None:
            return None
        return _lookup(origin[0], origin[1])
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        origin = module.imports.get(func.value.id)
        if origin is None:
            return None
        module_name = (
            origin[0] if origin[1] is None else f'{origin[0]}.{origin[1]}'
        )
        return _lookup(module_name, func.attr)
    return None


def _lookup(module_name: str, name: str):
    path = _path_of(module_name)
    if path is None:
        return None
    module = _module(path)
    if name in module.functions:
        return module, module.functions[name]
    origin = module.imports.get(name)
    if origin is not None and origin[1] is not None:
        return _lookup(origin[0], origin[1])
    return None


def _constructor(module: _Module, cls: ast.ClassDef):
    """`__init__` of the class or of a base class in the same module."""
    for node in cls.body:
        if isinstance(node, ast.FunctionDef) and node.name == '__init__':
            return node
    for base in cls.bases:
        if isinstance(base, ast.Name) and isinstance(
            module.functions.get(base.id), ast.ClassDef
        ):
            found = _constructor(module, module.functions[base.id])
            if found is not None:
                return found
    return None


def _parameter(function, slot) -> str | None:
    arguments = function.args
    positional = [*arguments.posonlyargs, *arguments.args]
    names = [a.arg for a in positional + arguments.kwonlyargs]
    if isinstance(slot, int):
        return positional[slot].arg if slot < len(positional) else None
    return slot if slot in names else None
