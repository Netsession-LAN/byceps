"""
byceps.services.tournament.slot_assignment_checks
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Whether an admin may put a participant into a match slot by hand.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db

from .dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
)
from .field_membership import filter_field
from .models import MatchID, ParticipantID, TournamentID
from .tournament_queries import ACTIVE_PARTICIPANT_STATUS_VALUES


def check_participant_assignable(
    tournament_id: TournamentID,
    db_match: DbTournamentMatch,
    match_id: MatchID,
    slot_no: int,
    participant_id: ParticipantID,
) -> str | None:
    """Return an error message if the participant must not be put into
    that slot of the match."""
    db_participant = db.session.scalar(
        filter_field(
            select(DbTournamentParticipant)
            .filter_by(id=participant_id, tournament_id=tournament_id)
            .filter(
                DbTournamentParticipant.status.in_(
                    ACTIVE_PARTICIPANT_STATUS_VALUES
                )
            ),
            {tournament_id},
        )
    )
    if db_participant is None:
        return gettext('Unknown participant.')

    duplicate_in_match = db.session.scalar(
        select(DbTournamentMatchSlot.id)
        .filter_by(match_id=match_id, participant_id=participant_id)
        .filter(DbTournamentMatchSlot.slot_no != slot_no)
    )
    if duplicate_in_match is not None:
        return gettext('The participant is already assigned to this match.')

    duplicate_in_round = db.session.scalar(
        select(DbTournamentMatchSlot.id)
        .join(
            DbTournamentMatch,
            DbTournamentMatch.id == DbTournamentMatchSlot.match_id,
        )
        .filter(DbTournamentMatch.stage_id == db_match.stage_id)
        .filter(DbTournamentMatch.round_no == db_match.round_no)
        .filter(DbTournamentMatchSlot.participant_id == participant_id)
        .filter(DbTournamentMatchSlot.match_id != match_id)
    )
    if duplicate_in_round is not None:
        return gettext('The participant is already assigned in this round.')

    return None
