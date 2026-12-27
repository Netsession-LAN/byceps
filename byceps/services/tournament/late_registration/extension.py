"""
byceps.services.tournament.late_registration.extension
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Hook late registration into the tournament core (see
`byceps.services.tournament.extensions`).

The hooks are registered once, when this module is imported. A
tournament without late registration is not affected by them.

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
from byceps.services.tournament.registration_window import (
    register_registration_window_policy,
)

from .hooks import (
    decide_field_change,
    decide_registration_window,
    resolve_checkin_window,
)


def register_admin(blueprint: Blueprint) -> None:
    from .blueprints.admin.registration import register_admin_parts

    register_admin_parts(blueprint)


def register_site(blueprint: Blueprint) -> None:
    from .blueprints.site.registration import register_site_parts

    register_site_parts(blueprint)


def _register() -> None:
    register_field_change_policy(decide_field_change)
    register_registration_window_policy(decide_registration_window)
    register_checkin_window_resolver(resolve_checkin_window)


_register()
