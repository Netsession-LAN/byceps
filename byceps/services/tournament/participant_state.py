"""
byceps.services.tournament.participant_state
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Status helpers for participants, matches and tournaments, shared by the service modules.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import UserID
from byceps.util.result import Err, Ok, Result

from .dbmodels import (
    DbTournament,
    DbTournamentParticipant,
    DbTournamentTeamMember,
)
from .field_membership import filter_field, find_registration_overflow_handler
from .models import (
    ParticipantType,
    Tournament,
    TournamentID,
    TournamentStatus,
)
from .participant_match_state import (
    calculate_match_state_for_slots as calculate_match_state_for_slots,
    get_participant_status_value_by_participant_id_for_slots as get_participant_status_value_by_participant_id_for_slots,
    refresh_match_states_for_participant_readiness as refresh_match_states_for_participant_readiness,
)
from .tournament_queries import (
    ACTIVE_PARTICIPANT_STATUS_VALUES,
    find_db_tournament_for_party,
)


def count_active_participants_for_tournament(
    party_id: PartyID, tournament_id: TournamentID
) -> int:
    if find_db_tournament_for_party(party_id, tournament_id) is None:
        return 0

    count = db.session.scalar(
        filter_field(
            select(db.func.count(DbTournamentParticipant.id))
            .filter_by(tournament_id=tournament_id)
            .filter(
                DbTournamentParticipant.status.in_(
                    ACTIVE_PARTICIPANT_STATUS_VALUES
                )
            ),
            {tournament_id},
        )
    )
    return int(count or 0)


def get_tournament_status_value(tournament_id: TournamentID) -> str:
    return (
        db.session.scalar(
            select(DbTournament.status).filter_by(id=tournament_id)
        )
        or TournamentStatus.draft.value
    )


def validate_participant_limit(
    participant_limit: int | None,
) -> Result[None, str]:
    if participant_limit is None:
        return Ok(None)

    if participant_limit < 2:
        return Err(gettext('The participant limit must be at least 2.'))

    return Ok(None)


def is_user_already_active_participant(
    tournament_id: TournamentID, user_id: UserID
) -> bool:
    direct_assignment_exists = db.session.scalar(
        select(db.func.count(DbTournamentParticipant.id))
        .filter_by(tournament_id=tournament_id, user_id=user_id)
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    )
    if direct_assignment_exists:
        return True

    team_membership_exists = db.session.scalar(
        select(db.func.count(DbTournamentTeamMember.id))
        .join(
            DbTournamentParticipant,
            DbTournamentTeamMember.participant_id == DbTournamentParticipant.id,
        )
        .filter(DbTournamentTeamMember.user_id == user_id)
        .filter(DbTournamentParticipant.tournament_id == tournament_id)
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    )
    return bool(team_membership_exists)


def is_tournament_full(
    tournament: Tournament, active_participant_count: int
) -> bool:
    return (
        tournament.participant_limit is not None
        and active_participant_count >= tournament.participant_limit
    )


def is_registration_full(
    tournament: Tournament, active_participant_count: int
) -> bool:
    """Return whether one more registration would be refused: the
    tournament is full, and no extension takes registrations beyond its
    limit."""
    return (
        is_tournament_full(tournament, active_participant_count)
        and find_registration_overflow_handler(tournament) is None
    )


def find_db_active_participant_for_user(
    tournament_id: TournamentID, user_id: UserID
) -> DbTournamentParticipant | None:
    db_participant = db.session.scalar(
        select(DbTournamentParticipant)
        .filter_by(tournament_id=tournament_id, user_id=user_id)
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    )
    if db_participant is not None:
        return db_participant

    return db.session.scalar(
        select(DbTournamentParticipant)
        .join(
            DbTournamentTeamMember,
            DbTournamentTeamMember.participant_id == DbTournamentParticipant.id,
        )
        .filter(DbTournamentParticipant.tournament_id == tournament_id)
        .filter(DbTournamentTeamMember.user_id == user_id)
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    )


def is_team_member_without_captaincy(
    tournament_id: TournamentID, user_id: UserID
) -> bool:
    """Return `True` if the user plays in a team of the tournament
    without being its captain."""
    db_participant = find_db_active_participant_for_user(tournament_id, user_id)
    return (
        db_participant is not None
        and db_participant.type == ParticipantType.team.value
        and db_participant.manager_user_id != user_id
    )
