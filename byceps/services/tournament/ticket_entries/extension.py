"""
byceps.services.tournament.ticket_entries.extension
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Hook the participants from tickets into the tournament core (see
`byceps.services.tournament.extensions`).

The hooks are registered once, when this module is imported. A
tournament without an assigned ticket category is not affected by them.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask import Blueprint

from byceps.services.tournament.field_changes import (
    register_field_change_policy,
)
from byceps.services.tournament.field_membership import (
    register_field_manager_check,
)
from byceps.services.tournament.self_registration import (
    register_self_registration_policy,
)

from .hooks import decide_field_change, refuse_self_registration
from .source_queries import has_sources


def register_admin(blueprint: Blueprint) -> None:
    from .blueprints.admin.registration import register_admin_parts

    register_admin_parts(blueprint)


def get_timer_tasks() -> list[Any]:
    from byceps.services.tournament.timers import TimerTask

    from .reconciliation_service import reconcile_tournaments

    return [
        TimerTask(
            run=reconcile_tournaments,
            message='reconciled {count} participant(s) with their tickets',
        ),
    ]


def _register() -> None:
    register_self_registration_policy(refuse_self_registration)
    register_field_change_policy(decide_field_change)
    register_field_manager_check(has_sources)


_register()
