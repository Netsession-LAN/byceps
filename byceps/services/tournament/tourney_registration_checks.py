"""
byceps.services.tournament.tourney_registration_checks
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Checks shared by the ways a user enters a tournament: registering solo,
creating a team, joining a team by invite code.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext

from byceps.services.user.models import UserID

from . import domain_service
from .eligibility import (
    validate_user_uses_ticket_for_party as _validate_user_uses_ticket_for_party,
)
from .models import Tournament
from .participant_state import (
    count_active_participants_for_tournament,
    is_tournament_full,
    is_user_already_active_participant,
)
from .registration_locks import (
    lock_tournament_for_registration,
    lock_user_coins,
)


def validate_user_can_enter_tournament(
    tournament: Tournament,
    user_id: UserID,
    *,
    check_capacity: bool,
) -> str | None:
    """Return the first error message, or `None` if the user may enter.

    Checks, in this order: registration open, ticket, not already an
    active participant and (if requested) the tournament not being full.
    Locks the tournament and the user's coins first, so that simultaneous
    registrations are checked one after the other.
    """
    party_id = tournament.party_id
    tournament_id = tournament.id

    lock_tournament_for_registration(tournament_id)
    lock_user_coins(user_id)

    validation_result = domain_service.validate_registration_open(
        tournament, datetime.utcnow()
    )
    if validation_result.is_err():
        return validation_result.unwrap_err()

    ticket_validation_result = _validate_user_uses_ticket_for_party(
        user_id, party_id
    )
    if ticket_validation_result.is_err():
        return ticket_validation_result.unwrap_err()

    if is_user_already_active_participant(tournament_id, user_id):
        return gettext(
            'You are already actively registered for this tournament.'
        )

    if check_capacity:
        return _get_capacity_error(tournament)

    return None


def _get_capacity_error(tournament: Tournament) -> str | None:
    active_participant_count = count_active_participants_for_tournament(
        tournament.party_id, tournament.id
    )
    if is_tournament_full(tournament, active_participant_count):
        return gettext('The tournament is full.')

    return None
