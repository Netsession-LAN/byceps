"""
The inventory of the tournament system as target files.

The inventory is generated from the code – the source tree
(`inventory_static`) and the running applications (`inventory_routes`,
`inventory_runtime`) – never maintained by hand. The target files
(`inventory_core.json` and one per further branch, see
`inventory_scopes`) hold the expected state; a test fails on every
difference, so whoever adds a route, a function, a setting, a state or
a table renews the files – and with them, every completeness proof has
to cover the new part.

A branch can add sections of its own: a module `inventory_sections_*.py`
next to this one with `SECTION_KINDS` and `collect(apps_on, apps_off)`.

Renew the files with::

    TOURNAMENT_INVENTORY_RENEW=1 uv run pytest \
        tests/integration/services/tournament/matrix/test_inventory.py

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import importlib
import json
import re

from flask import Flask

from .inventory_routes import collect_route_entries
from .inventory_runtime import (
    collect_config_entries,
    collect_jinja_entries,
    collect_table_entries,
)
from .inventory_scopes import (
    COUNTED,
    Inventory,
    is_compared,
    LIST,
    load_scope,
    MAPPING,
    merge,
    present_scopes,
    ROUTES,
    split_by_scope,
    target_file,
    TARGET_DIR,
)
from .inventory_static import collect_static_entries, Entry, ROOT


TARGET_FILE = target_file('core')
COMPOSE_FILE = ROOT / 'compose.yaml'

SECTION_KINDS = {
    'modules': LIST,
    'functions': LIST,
    'classes': LIST,
    'enums': MAPPING,
    'forms': MAPPING,
    'settings_keys': LIST,
    'signals': LIST,
    'audit_actions': LIST,
    'metrics': LIST,
    'commands': LIST,
    'timer_tasks': LIST,
    'permissions': LIST,
    'time_sites': COUNTED,
    'random_sites': COUNTED,
    'err_returns': COUNTED,
    'templates': LIST,
    'static_files': LIST,
    'routes': ROUTES,
    'tables': MAPPING,
    'template_filters': LIST,
    'template_globals': LIST,
    'config_options': LIST,
    'compose_commands': LIST,
}


def build_inventories(
    apps_on: dict[str, Flask], apps_off: dict[str, Flask]
) -> dict[str, Inventory]:
    """Collect everything and split it into one inventory per scope."""
    entries = collect_static_entries()
    entries['routes'] = list(collect_route_entries(apps_on, apps_off))
    entries['tables'] = list(collect_table_entries())
    entries['template_filters'] = list(
        collect_jinja_entries(apps_on, apps_off, 'filters')
    )
    entries['template_globals'] = list(
        collect_jinja_entries(apps_on, apps_off, 'globals')
    )
    entries['config_options'] = list(collect_config_entries())
    entries['compose_commands'] = list(_compose_commands(entries['commands']))
    kinds = dict(SECTION_KINDS)
    for module in _section_modules():
        kinds.update(module.SECTION_KINDS)
        entries.update(module.collect(apps_on, apps_off))
    return split_by_scope(entries, kinds, present_scopes())


def _section_modules() -> list:
    return [
        importlib.import_module(f'.{path.stem}', __package__)
        for path in sorted(TARGET_DIR.glob('inventory_sections_*.py'))
    ]


def _compose_commands(commands: list[Entry]) -> list[Entry]:
    """The `byceps` commands of the services in `compose.yaml` that
    belong to the tournament system, attributed to the module that
    defines the command."""
    if not COMPOSE_FILE.is_file():
        return []
    origins = {name: origin for origin, name, _ in commands}
    text = COMPOSE_FILE.read_text(encoding='utf-8')
    names = sorted(set(re.findall(r'byceps ([a-z-]*tournament[a-z-]*)', text)))
    return [(origins.get(name, 'compose.yaml'), name, None) for name in names]


def load_target() -> Inventory:
    """The sum of all target files that are present."""
    return merge(
        [
            load_scope(scope)
            for scope in present_scopes()
            if is_compared(scope) and target_file(scope).is_file()
        ]
    )


def differences(actual: dict, expected: dict) -> list[str]:
    """Readable differences per section: what is new, what is gone."""
    lines = []
    for section in sorted(actual.keys() | expected.keys()):
        new, gone = _section_difference(
            actual.get(section), expected.get(section)
        )
        lines += [f'{section}: new {item}' for item in new]
        lines += [f'{section}: gone {item}' for item in gone]
    return lines


def _section_difference(actual, expected) -> tuple[list[str], list[str]]:
    actual_items = _as_items(actual)
    expected_items = _as_items(expected)
    return (
        sorted(actual_items - expected_items),
        sorted(expected_items - actual_items),
    )


def _as_items(section) -> set[str]:
    if section is None:
        return set()
    if isinstance(section, dict):
        return {
            f'{key} = {json.dumps(value, sort_keys=True)}'
            for key, value in section.items()
        }
    return {json.dumps(item, sort_keys=True) for item in section}


def summary(inventory: dict) -> dict[str, int]:
    """The number of entries per section."""
    return {section: len(entries) for section, entries in inventory.items()}
