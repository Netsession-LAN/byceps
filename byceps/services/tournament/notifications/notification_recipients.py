"""
byceps.services.tournament.notifications.notification_recipients
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Users to notify about a match or a tournament.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournamentMatchSlot,
    DbTournamentParticipant,
    DbTournamentTeamMember,
)
from byceps.services.tournament.models import (
    MatchID,
    TournamentID,
)
from byceps.services.tournament.tournament_queries import (
    ACTIVE_PARTICIPANT_STATUS_VALUES,
)
from byceps.services.user.models import UserID


def get_match_involved_user_ids(match_id: MatchID) -> set[UserID]:
    db_slots = db.session.scalars(
        select(DbTournamentMatchSlot).filter_by(match_id=match_id)
    ).all()
    participant_ids = [
        slot.participant_id for slot in db_slots if slot.participant_id
    ]
    if not participant_ids:
        return set()

    db_participants = db.session.scalars(
        select(DbTournamentParticipant)
        .filter(DbTournamentParticipant.id.in_(participant_ids))
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    ).all()
    participant_ids = [participant.id for participant in db_participants]
    user_ids = _collect_participant_user_ids(db_participants)
    user_ids.update(
        db.session.scalars(
            select(DbTournamentTeamMember.user_id).filter(
                DbTournamentTeamMember.participant_id.in_(participant_ids)
            )
        ).all()
    )
    return user_ids


def get_active_user_ids_for_tournament(
    tournament_id: TournamentID,
) -> set[UserID]:
    db_participants = db.session.scalars(
        select(DbTournamentParticipant)
        .filter_by(tournament_id=tournament_id)
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    ).all()
    participant_ids = [participant.id for participant in db_participants]
    user_ids = _collect_participant_user_ids(db_participants)
    if participant_ids:
        user_ids.update(
            db.session.scalars(
                select(DbTournamentTeamMember.user_id).filter(
                    DbTournamentTeamMember.participant_id.in_(participant_ids)
                )
            ).all()
        )
    return user_ids


def _collect_participant_user_ids(
    db_participants: Sequence[DbTournamentParticipant],
) -> set[UserID]:
    """Return the participants' users and managers."""
    user_ids = {
        participant.user_id
        for participant in db_participants
        if participant.user_id is not None
    }
    user_ids.update(
        participant.manager_user_id
        for participant in db_participants
        if participant.manager_user_id is not None
    )
    return user_ids
