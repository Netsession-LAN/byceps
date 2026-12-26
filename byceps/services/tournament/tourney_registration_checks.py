"""
byceps.services.tournament.tourney_registration_checks
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Checks shared by the ways a user enters a tournament: registering solo,
creating a team, joining a team by invite code.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import replace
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
from .locks import lock_tournament, lock_user_coins
from .self_registration import get_self_registration_refusal


def validate_user_can_enter_tournament(
    tournament: Tournament,
    user_id: UserID,
    *,
    check_capacity: bool,
    joins_existing_team: bool = False,
) -> str | None:
    """Return the first error message, or `None` if the user may enter.

    Checks, in this order: registration open, users enter themselves
    (see `self_registration`), ticket, not already an active participant
    and (if requested) the tournament not being full.
    Joining an existing team is bound to the roster lock, not to the
    registration deadline.
    Locks the tournament and the user's coins first, so that simultaneous
    registrations are checked one after the other.
    """
    lock_tournament(tournament.id)
    lock_user_coins(user_id)

    return get_entry_refusal(
        tournament,
        user_id,
        check_capacity=check_capacity,
        joins_existing_team=joins_existing_team,
    )


def get_entry_refusal(
    tournament: Tournament,
    user_id: UserID,
    *,
    check_capacity: bool,
    joins_existing_team: bool = False,
) -> str | None:
    """Like `validate_user_can_enter_tournament`, but without locking:
    for a page that offers a way in only if it can succeed."""
    return _get_tournament_refusal(
        tournament, joins_existing_team
    ) or _get_user_refusal(tournament, user_id, check_capacity=check_capacity)


def _get_tournament_refusal(
    tournament: Tournament, joins_existing_team: bool
) -> str | None:
    """Return why nobody may enter the tournament right now, if so."""
    validation_result = domain_service.validate_registration_open(
        (
            replace(tournament, registration_deadline=None)
            if joins_existing_team
            else tournament
        ),
        datetime.utcnow(),
    )
    if validation_result.is_err():
        return validation_result.unwrap_err()

    return get_self_registration_refusal(tournament)


def _get_user_refusal(
    tournament: Tournament, user_id: UserID, *, check_capacity: bool
) -> str | None:
    """Return why the user may not enter the tournament, if so."""
    ticket_validation_result = _validate_user_uses_ticket_for_party(
        user_id, tournament.party_id
    )
    if ticket_validation_result.is_err():
        return ticket_validation_result.unwrap_err()

    if is_user_already_active_participant(tournament.id, user_id):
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
