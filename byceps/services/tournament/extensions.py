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
registered on the application. An extension is active if its module is
listed here.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from importlib import import_module
from types import ModuleType
from typing import Any

from flask import Blueprint


EXTENSION_MODULE_NAMES: list[str] = [
    'byceps.services.tournament.notifications.extension',
]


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
    return [import_module(name) for name in EXTENSION_MODULE_NAMES]
