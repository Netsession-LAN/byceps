"""
Target files of the inventory, one per branch.

Each branch that adds to the tournament system brings its own target
file `inventory_<scope>.json` next to this module (`inventory_core.json`
for the tournament system itself). A file names the source paths its
branch owns (`"scope": {"owned_paths": [...]}`); the core file owns
everything nobody else claims. An entry belongs to the core when any of
its origins does, otherwise to the scope that owns its first origin.

So a branch adds a file instead of changing another branch's file, and
the inventory test demands the sum of the files that are present: code
of a branch without its target file lands in the core and fails there.

Extensions (a subpackage of `byceps/services/tournament/` with a module
`extension`) are outside the core's scope: each one is a scope of its
own (`extension:<name>`) that has no target file here and is not
compared – an extension tests itself on its own branch. A command
module (`byceps/cli/commands/`) belongs to an extension when it imports
the extension, or when only such modules import it.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
from typing import Any

from .inventory_static import Entry


TARGET_DIR = Path(__file__).parent
ROOT = TARGET_DIR.resolve().parents[4]
PACKAGE = ROOT / 'byceps' / 'services' / 'tournament'
COMMANDS = ROOT / 'byceps' / 'cli' / 'commands'
CORE = 'core'
EXTENSION_PREFIX = 'extension:'
SCOPE_KEY = 'scope'

LIST = 'list'
MAPPING = 'mapping'
COUNTED = 'counted'
ROUTES = 'routes'

type Inventory = dict[str, Any]


def target_file(scope: str) -> Path:
    return TARGET_DIR / f'inventory_{scope}.json'


def present_scopes() -> dict[str, list[str]]:
    """Map each scope with a target file to the paths it owns."""
    scopes = {CORE: []}
    for path in sorted(TARGET_DIR.glob('inventory_*.json')):
        scope = path.stem.removeprefix('inventory_')
        data = json.loads(path.read_text(encoding='utf-8'))
        scopes[scope] = data.get(SCOPE_KEY, {}).get('owned_paths', [])
    claimed = {prefix for owned in scopes.values() for prefix in owned}
    extensions = extension_packages()
    commands = extension_command_modules(extensions)
    for name, prefix in extensions.items():
        if prefix not in claimed:
            owned = [prefix, *commands.get(name, [])]
            scopes[EXTENSION_PREFIX + name] = owned
    return scopes


def extension_command_modules(
    extensions: dict[str, str],
) -> dict[str, list[str]]:
    """Map an extension to the command modules that serve it alone:
    they import the extension, or only such modules import them."""
    texts = {
        path: path.read_text(encoding='utf-8')
        for path in sorted(COMMANDS.glob('*.py'))
    }
    owners = {
        path: name
        for path, text in texts.items()
        for name in extensions
        if f'byceps.services.tournament.{name}.' in text
    }
    for path in texts:
        importers = {
            other
            for other, text in texts.items()
            if other != path and f'from .{path.stem} import' in text
        }
        names = {owners.get(importer) for importer in importers}
        if path not in owners and len(names) == 1 and None not in names:
            owners[path] = names.pop()
    result: dict[str, list[str]] = defaultdict(list)
    for path, name in sorted(owners.items()):
        result[name].append(path.relative_to(ROOT).as_posix())
    return result


def extension_packages() -> dict[str, str]:
    """Map the name of each extension subpackage to its source path."""
    return {
        path.parent.name: path.parent.relative_to(ROOT).as_posix() + '/'
        for path in sorted(PACKAGE.glob('*/extension.py'))
    }


def is_compared(scope: str) -> bool:
    """Whether the scope has a target file in this directory."""
    return not scope.startswith(EXTENSION_PREFIX)


def split_by_scope(
    entries: dict[str, list[Entry]],
    kinds: dict[str, str],
    scopes: dict[str, list[str]],
) -> dict[str, Inventory]:
    """Build one inventory per scope from the collected entries."""
    result: dict[str, Inventory] = {
        scope: {SCOPE_KEY: {'owned_paths': owned}}
        for scope, owned in scopes.items()
    }
    for section, section_entries in entries.items():
        grouped = _group(section_entries)
        for scope in result:
            result[scope][section] = _empty(kinds[section])
        for key, (origins, values) in sorted(grouped.items()):
            scope = _scope_of(origins, scopes)
            _add(result[scope][section], kinds[section], key, values)
    for inventory in result.values():
        inventory['routes'] = sorted(
            inventory.get('routes', []),
            key=lambda r: (r['app'], r['rule'], r['method']),
        )
    return {scope: dict(sorted(inv.items())) for scope, inv in result.items()}


def _group(entries: list[Entry]) -> dict[str, tuple[list[str], list[Any]]]:
    grouped: dict[str, tuple[list[str], list[Any]]] = defaultdict(
        lambda: ([], [])
    )
    for origin, key, value in entries:
        grouped[key][0].append(origin)
        grouped[key][1].append(value)
    return grouped


def _scope_of(origins: list[str], scopes: dict[str, list[str]]) -> str:
    owners = {
        next(
            (
                scope
                for scope, owned in scopes.items()
                if any(origin.startswith(prefix) for prefix in owned)
            ),
            CORE,
        )
        for origin in origins
    }
    if CORE in owners:
        return CORE
    return sorted(owners)[0]


def _empty(kind: str):
    return {} if kind in (MAPPING, COUNTED) else []


def _add(section, kind: str, key: str, values: list[Any]) -> None:
    if kind == LIST:
        section.append(key)
    elif kind == MAPPING:
        section[key] = values[0]
    elif kind == COUNTED:
        section[key] = len(values)
    else:
        section.append(values[0])


def load_scope(scope: str) -> Inventory:
    return json.loads(target_file(scope).read_text(encoding='utf-8'))


def write_scope(scope: str, inventory: Inventory) -> None:
    target_file(scope).write_text(
        json.dumps(inventory, indent=1, ensure_ascii=False) + '\n',
        encoding='utf-8',
        newline='\n',
    )


def merge(inventories: list[Inventory]) -> Inventory:
    """The sum of several scope inventories, in the same shape."""
    merged: Inventory = {}
    for inventory in inventories:
        for section, content in inventory.items():
            if section == SCOPE_KEY:
                continue
            if isinstance(content, dict):
                merged.setdefault(section, {}).update(content)
            else:
                merged.setdefault(section, []).extend(content)
    for section, content in merged.items():
        if isinstance(content, dict):
            merged[section] = dict(sorted(content.items()))
        elif section == 'routes':
            content.sort(key=lambda r: (r['app'], r['rule'], r['method']))
        else:
            content.sort()
    return dict(sorted(merged.items()))
