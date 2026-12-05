"""
byceps.services.tournament.blueprints.site.user_state_registration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Whether the current user may register for a tournament or unregister
from it now, and whether the registration is closed for them.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.tournament.models import TournamentStatus


def may_register(
    tournament,
    can_participate,
    user_is_registered: bool,
    is_full,
    has_enough_coins,
):
    return (
        can_participate
        and _is_registration_phase(tournament)
        and _has_free_place(user_is_registered, is_full, has_enough_coins)
    )


def _is_registration_phase(tournament) -> bool:
    return (
        tournament.registration_open
        and tournament.status == TournamentStatus.draft
    )


def _has_free_place(
    user_is_registered: bool, is_full, has_enough_coins
) -> bool:
    return not user_is_registered and not is_full and has_enough_coins


def is_registration_closed(
    tournament, can_participate, user_is_registered: bool
) -> bool:
    """A player who is not registered learns that the registration is
    closed while the tournament has not ended."""
    return (
        can_participate
        and not user_is_registered
        and tournament.status in {TournamentStatus.draft, TournamentStatus.live}
        and not _is_registration_phase(tournament)
    )


def may_unregister(tournament, can_participate, user_is_registered: bool):
    return (
        can_participate
        and user_is_registered
        and tournament.status == TournamentStatus.draft
    )
