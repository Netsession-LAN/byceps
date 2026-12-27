"""
Tell the time sites of the inventory that feed a comparison (deadline,
window, lock) from those that only stamp a stored `…_at` value.

A clock read counts as a timestamp only if its value goes nowhere but
into a keyword argument or an attribute named `…_at` (directly, or via
a local name used only that way). Everything else counts as a
comparison and has to be tested at its boundary (proof N14).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import ast
from functools import cache

from .inventory_static import ROOT, TIME_CALLS


COMPARISON = 'comparison'
TIMESTAMP = 'timestamp'
STAMP_SUFFIX = '_at'


def classify(site: str) -> str:
    """`comparison` or `timestamp` for `path:function`."""
    path, function = site.split(':', 1)
    kinds = _kinds_by_function(path).get(function, [COMPARISON])
    return COMPARISON if COMPARISON in kinds else TIMESTAMP


@cache
def _kinds_by_function(path: str) -> dict[str, list[str]]:
    tree = ast.parse((ROOT / path).read_text(encoding='utf-8'))
    _link_parents(tree)
    kinds: dict[str, list[str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _is_clock_read(node):
            owner = _owner(node)
            kinds.setdefault(_qualified_name(owner), []).append(
                _kind(node, owner)
            )
    return kinds


def _link_parents(tree: ast.AST) -> None:
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            child.parent = parent  # type: ignore[attr-defined]


def _is_clock_read(call: ast.Call) -> bool:
    func = call.func
    return (
        isinstance(func, ast.Attribute)
        and func.attr in TIME_CALLS
        and 'date' in ast.unparse(func.value)
    )


def _owner(node: ast.AST) -> ast.AST | None:
    current = getattr(node, 'parent', None)
    while current is not None and not isinstance(
        current, ast.FunctionDef | ast.AsyncFunctionDef
    ):
        current = getattr(current, 'parent', None)
    return current


def _qualified_name(owner: ast.AST | None) -> str:
    names = []
    current = owner
    while current is not None:
        if isinstance(
            current, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef
        ):
            names.append(current.name)
        current = getattr(current, 'parent', None)
    return '.'.join(reversed(names)) or '<module>'


def _kind(call: ast.Call, owner: ast.AST | None) -> str:
    value = _outermost_value(call)
    if _is_stamp_use(value):
        return TIMESTAMP
    name = _assigned_name(value)
    if name is not None and owner is not None:
        uses = _loads_of(owner, name)
        if uses and all(_is_stamp_use(use) for use in uses):
            return TIMESTAMP
    return COMPARISON


def _outermost_value(node: ast.AST) -> ast.AST:
    """`datetime.utcnow().replace(…)` is still the clock value."""
    current = node
    while True:
        attribute = getattr(current, 'parent', None)
        call = getattr(attribute, 'parent', None)
        if not (
            isinstance(attribute, ast.Attribute)
            and isinstance(call, ast.Call)
            and call.func is attribute
        ):
            return current
        current = call


def _is_stamp_use(node: ast.AST) -> bool:
    parent = getattr(node, 'parent', None)
    if isinstance(parent, ast.keyword):
        return (parent.arg or '').endswith(STAMP_SUFFIX)
    if isinstance(parent, ast.Assign) and parent.value is node:
        return all(_is_stamp_target(t) for t in parent.targets)
    return False


def _is_stamp_target(target: ast.AST) -> bool:
    return isinstance(target, ast.Attribute) and target.attr.endswith(
        STAMP_SUFFIX
    )


def _assigned_name(node: ast.AST) -> str | None:
    parent = getattr(node, 'parent', None)
    if (
        isinstance(parent, ast.Assign)
        and len(parent.targets) == 1
        and isinstance(parent.targets[0], ast.Name)
    ):
        return parent.targets[0].id
    return None


def _loads_of(owner: ast.AST, name: str) -> list[ast.AST]:
    return [
        node
        for node in ast.walk(owner)
        if isinstance(node, ast.Name)
        and node.id == name
        and isinstance(node.ctx, ast.Load)
    ]
