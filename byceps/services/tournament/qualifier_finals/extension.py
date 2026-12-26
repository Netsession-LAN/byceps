"""
byceps.services.tournament.qualifier_finals.extension
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Hooks the main round from several qualifier stages into the tournament
core: a stage filled with qualifiers can be drawn automatically once
its source stages are completed, seeded by rank, with byes for missing
places, and with a start of its own.

Everything is registered once, when this module is imported. As long
as no stage has one of the settings (see `settings`), everything works
as without this extension.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import Blueprint

from byceps.services.tournament.participant_sources import (
    register_stage_selector_resolver,
)
from byceps.services.tournament.stage_start_times import (
    register_stage_start_resolver,
)

from . import auto_generation  # noqa: F401 - connects to the signal
from .selection import find_stage_selector
from .start_times import find_stage_start


def register_admin(blueprint: Blueprint) -> None:
    from .blueprints.admin.registration import register_admin_parts

    register_admin_parts(blueprint)


def _register() -> None:
    register_stage_selector_resolver(find_stage_selector)
    register_stage_start_resolver(find_stage_start)


_register()
