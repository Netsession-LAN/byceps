"""
byceps.services.tournament.divisions.extension
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Hook the divisions into the tournament core (see
`byceps.services.tournament.extensions`).

The hooks are registered once, when this module is imported. A
tournament without divisions is not affected by them.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import Blueprint

from byceps.services.tournament.checkin_windows import (
    register_checkin_window_resolver,
)
from byceps.services.tournament.field_changes import (
    register_field_change_policy,
)
from byceps.services.tournament.field_membership import (
    register_field_manager_check,
)
from byceps.services.tournament.participant_sources import (
    register_stage_selector_resolver,
)
from byceps.services.tournament.stage_start_times import (
    register_stage_start_resolver,
)

from .division_queries import has_divisions
from .hooks import (
    decide_field_change,
    find_checkin_window,
    find_stage_selector,
    find_stage_start,
)


def register_admin(blueprint: Blueprint) -> None:
    from .blueprints.admin.registration import register_admin_parts

    register_admin_parts(blueprint)


def register_site(blueprint: Blueprint) -> None:
    from .blueprints.site.registration import register_site_parts

    register_site_parts(blueprint)


def _register() -> None:
    register_stage_selector_resolver(find_stage_selector)
    register_stage_start_resolver(find_stage_start)
    register_checkin_window_resolver(find_checkin_window)
    register_field_change_policy(decide_field_change)
    register_field_manager_check(has_divisions)


_register()
