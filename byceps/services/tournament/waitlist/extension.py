"""
byceps.services.tournament.waitlist.extension
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Hook the waiting list into the tournament core (see
`byceps.services.tournament.extensions`).

The hooks are registered once, when this module is imported. A
tournament without a waiting list is not affected by them.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import Blueprint

from byceps.services.tournament import signals
from byceps.services.tournament.field_membership import (
    register_field_closing_handler,
    register_field_filter,
    register_registration_overflow_handler,
    RegistrationOverflowHandler,
)

from .hooks import (
    accepts_registration_overflow,
    close_field,
    get_participant_ids_outside_field,
    on_participant_left,
    on_stage_generated,
    on_tournament_published,
    take_registration_overflow,
)


def register_admin(blueprint: Blueprint) -> None:
    from .blueprints.admin.registration import register_admin_parts

    register_admin_parts(blueprint)


def register_site(blueprint: Blueprint) -> None:
    from .blueprints.site.registration import register_site_parts

    register_site_parts(blueprint)


def _register() -> None:
    register_field_filter(get_participant_ids_outside_field)
    register_registration_overflow_handler(
        RegistrationOverflowHandler(
            accepts=accepts_registration_overflow,
            take=take_registration_overflow,
        )
    )
    register_field_closing_handler(close_field)
    for signal, receiver in [
        (signals.participant_removed, on_participant_left),
        (signals.participant_disqualified, on_participant_left),
        (signals.tournament_published, on_tournament_published),
        (signals.stage_generated, on_stage_generated),
    ]:
        signal.connect(receiver, weak=False)


_register()
