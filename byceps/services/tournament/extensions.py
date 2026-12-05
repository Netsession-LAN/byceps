"""
byceps.services.tournament.extensions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Optional parts of the tournament system (e.g. notifications).

An extension is a module that the tournament core does not import
directly. It hooks into the core by connecting to its signals (see
`signals`) and by adding routes, templates and template context to the
core blueprints. For that it may provide these functions:

- `register_admin(blueprint)`: called with the admin blueprint,
- `register_site(blueprint)`: called with the site blueprint,
- `get_timer_tasks()`: returns time-driven tasks (`timers.TimerTask`)
    for the `run-tournament-timers` command.

Both are called while the blueprint is being set up, i.e. before it is
registered on the application.

An extension is a subpackage of the tournament package that contains a
module named `extension` (e.g.
`byceps.services.tournament.notifications.extension`). Every such module
is found and active; extensions are called in the order of their
package names. So an extension is added without changing a list that
other extensions change, too.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from importlib import import_module
from pathlib import Path
import pkgutil
from types import ModuleType
from typing import Any

from flask import Blueprint


EXTENSION_MODULE_NAME = 'extension'


_loaded: list[bool] = []


def load_extensions() -> None:
    """Import the extension modules, once per process.

    The services call this before they look at the hooks extensions
    register with them (stage pairs, preliminary round options, stage
    engines, stage rankers, check-in windows, field change policies,
    self-registration policies, registration window policies, result
    checks, match tags, stage selectors, stage starts, field hooks), so
    that these are in place in every process – also in one that sets up
    neither the admin nor the site blueprint, such as the API or a
    command.
    """
    if _loaded:
        return

    _loaded.append(True)
    _load_extensions()


def register_admin_extensions(blueprint: Blueprint) -> None:
    """Let the extensions add to the admin blueprint."""
    _call_extensions('register_admin', blueprint)


def register_site_extensions(blueprint: Blueprint) -> None:
    """Let the extensions add to the site blueprint."""
    _call_extensions('register_site', blueprint)


def get_extension_timer_tasks() -> list[Any]:
    """Return the time-driven tasks of the extensions."""
    tasks = []
    for extension in _load_extensions():
        function = getattr(extension, 'get_timer_tasks', None)
        if function is not None:
            tasks.extend(function())
    return tasks


def _call_extensions(function_name: str, blueprint: Blueprint) -> None:
    for extension in _load_extensions():
        function = getattr(extension, function_name, None)
        if function is not None:
            function(blueprint)


def _load_extensions() -> list[ModuleType]:
    return [import_module(name) for name in find_extension_module_names()]


def find_extension_module_names() -> list[str]:
    """Return the names of the extension modules, sorted by package.

    The subpackages are only looked at, not imported.
    """
    package_name = __name__.rpartition('.')[0]
    package_paths = list(import_module(package_name).__path__)
    return [
        f'{package_name}.{name}.{EXTENSION_MODULE_NAME}'
        for name in _find_subpackage_names(package_paths)
        if _has_extension_module(package_paths, name)
    ]


def _find_subpackage_names(package_paths: list[str]) -> list[str]:
    return sorted(
        info.name for info in pkgutil.iter_modules(package_paths) if info.ispkg
    )


def _has_extension_module(package_paths: list[str], name: str) -> bool:
    subpackage_paths = [str(Path(path) / name) for path in package_paths]
    return any(
        info.name == EXTENSION_MODULE_NAME
        for info in pkgutil.iter_modules(subpackage_paths)
    )
