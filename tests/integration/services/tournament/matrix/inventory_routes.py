"""
Inventory of the routes of the tournament system, read from the URL
maps of the running admin, site and API applications: every rule ×
method that exists with the tournament system switched on but not with
it switched off, with its endpoint, its access guard (from the
decorators of the view function) and its parameters.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from functools import cache
import inspect
from pathlib import Path

from flask import Flask

from .inventory_static import Entry, ROOT


IGNORED_METHODS = frozenset({'HEAD', 'OPTIONS'})
GUARD_NAMES = {
    'login_required': 'login',
    'api_token_required': 'api_token',
    'tournament_referee_required': 'referee',
}


def collect_route_entries(
    apps_on: dict[str, Flask], apps_off: dict[str, Flask]
) -> Iterator[Entry]:
    """Yield one entry per tournament rule × method of each app."""
    for app_name, app in sorted(apps_on.items()):
        existing = _rule_keys(apps_off[app_name])
        for rule in app.url_map.iter_rules():
            if (rule.rule, rule.endpoint) in existing:
                continue
            view = inspect.unwrap(app.view_functions[rule.endpoint])
            for method in sorted(rule.methods - IGNORED_METHODS):
                yield _route_entry(app_name, method, rule, view)


def _rule_keys(app: Flask) -> set[tuple[str, str]]:
    return {(rule.rule, rule.endpoint) for rule in app.url_map.iter_rules()}


def _route_entry(app_name: str, method: str, rule, view) -> Entry:
    origin = module_path(view.__module__)
    route = {
        'app': app_name,
        'method': method,
        'rule': rule.rule,
        'endpoint': rule.endpoint,
        'guard': guard_of(view.__module__, view.__name__),
        'id_params': sorted(rule.arguments),
    }
    return origin, f'{app_name} {method} {rule.rule}', route


def module_path(module: str) -> str:
    return Path(*module.split('.')).with_suffix('.py').as_posix()


def guard_of(module: str, function_name: str) -> str:
    """The access guards among the decorators: every
    `permission_required(…)` with its permission, and every other
    decorator whose name ends with `_required`.
    """
    decorators = _decorators(module).get(function_name, [])
    found = [label for d in decorators if (label := _guard_label(d))]
    return '+'.join(found) or 'none'


def _guard_label(decorator: ast.expr) -> str | None:
    target = decorator.func if isinstance(decorator, ast.Call) else decorator
    name = ast.unparse(target).rsplit('.', 1)[-1]
    if name == 'permission_required' and isinstance(decorator, ast.Call):
        return 'perm:' + ', '.join(
            str(ast.literal_eval(arg)) for arg in decorator.args
        )
    if name.endswith('_required'):
        return GUARD_NAMES.get(name, name.removesuffix('_required'))
    return None


@cache
def _decorators(module: str) -> dict[str, list[ast.expr]]:
    path = ROOT / module_path(module)
    if not path.is_file():
        return {}
    tree = ast.parse(path.read_text(encoding='utf-8'))
    return {
        node.name: node.decorator_list
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    }
