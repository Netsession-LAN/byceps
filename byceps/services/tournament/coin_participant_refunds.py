"""
byceps.services.tournament.coin_participant_refunds
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Refund the coins paid for a participant that leaves the field without
being removed (one that missed the check-in, a team that is not ready
when the tournament starts), and for a member taken out of a team.
Whether a refund is due follows the refund rules (`coin_refund_rules`).

Within the caller's transaction, under the tournament lock.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select

from byceps.database import db
from byceps.services.user.models import User, UserID

from .coin_service import (
    get_coin_settings,
    refund_coins_for_tournament_registration_if_available,
)
from .dbmodels import DbTournamentParticipant, DbTournamentTeamMember
from .models import RegistrationState, Tournament
from .registration_service import set_registration_state_for_user
from .team_coins_and_readiness import reset_ready_if_incomplete


def refund_coins_of_participants(
    tournament: Tournament,
    db_participants: Iterable[DbTournamentParticipant],
    initiator_id: UserID | None,
) -> None:
    """Refund what was paid for each participant, if due."""
    if (
        not get_coin_settings(tournament.party_id).enabled
        or tournament.coin_cost <= 0
    ):
        return

    for db_participant in db_participants:
        for user_id in get_payer_candidates(db_participant):
            refund_coins_for_tournament_registration_if_available(
                tournament.party_id,
                tournament,
                user_id,
                participant_id=db_participant.id,
                created_by_user_id=initiator_id,
            )


def get_payer_candidates(
    db_participant: DbTournamentParticipant,
) -> set[UserID]:
    """The users who may have paid for the participant: the player, the
    captain and the team members. Only what each one actually paid and
    has not got back yet is refunded."""
    user_ids = set(
        db.session.scalars(
            select(DbTournamentTeamMember.user_id).filter_by(
                participant_id=db_participant.id
            )
        )
    )
    if db_participant.user_id is not None:
        user_ids.add(db_participant.user_id)
    if db_participant.manager_user_id is not None:
        user_ids.add(db_participant.manager_user_id)
    return user_ids


def release_team_member(
    tournament: Tournament,
    db_participant: DbTournamentParticipant,
    member_user_id: UserID,
    initiator: User,
) -> None:
    """After a member has been taken out of a team: cancel the member's
    registration, refund what the member paid (if due) and take back
    the team's ready state if it is no longer complete."""
    set_registration_state_for_user(
        tournament.id, member_user_id, RegistrationState.canceled
    )
    refund_coins_for_tournament_registration_if_available(
        tournament.party_id,
        tournament,
        member_user_id,
        participant_id=db_participant.id,
        created_by_user_id=initiator.id,
    )
    reset_ready_if_incomplete(
        db_participant, tournament.team_size, tournament.substitute_count
    )
