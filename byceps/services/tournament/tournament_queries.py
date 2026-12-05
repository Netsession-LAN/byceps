"""
byceps.services.tournament.tournament_queries
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Read-only lookups shared by the tournament service modules: tournaments,
stages, participants, site paths, score parsing and FlatOut 2 races.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import replace

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import UserID
from byceps.util.result import Err, Ok, Result

from .dbmodels import (
    DbTournament,
    DbTournamentParticipant,
    DbTournamentStage,
    DbTournamentTeamMember,
)
from .field_membership import filter_field
from .models import (
    Participant,
    ParticipantStatus,
    Stage,
    StageStatus,
    Tournament,
    TournamentID,
    TournamentStatus,
)
from .service_helpers import (
    db_participant_to_model,
    db_stage_to_model,
    db_tournament_to_model,
)


ACTIVE_PARTICIPANT_STATUS_VALUES = {
    ParticipantStatus.forming.value,
    ParticipantStatus.ready.value,
    ParticipantStatus.locked.value,
}


def get_stages_for_tournament(
    party_id: PartyID, tournament_id: TournamentID
) -> list[Stage]:
    db_tournament = find_db_tournament_for_party(party_id, tournament_id)
    if db_tournament is None:
        return []

    db_stages = db.session.scalars(
        select(DbTournamentStage)
        .filter_by(tournament_id=tournament_id)
        .order_by(DbTournamentStage.order_no.asc())
    ).all()
    return [
        _db_stage_to_model_with_effective_status(
            item, tournament_status=db_tournament.status
        )
        for item in db_stages
    ]


def get_participants_for_tournament(
    party_id: PartyID,
    tournament_id: TournamentID,
    *,
    include_dropped: bool = False,
    include_outside_field: bool = False,
) -> list[Participant]:
    """Return the participants of the tournament's field, or, with
    `include_outside_field`, all registered participants."""
    if find_db_tournament_for_party(party_id, tournament_id) is None:
        return []

    stmt = (
        select(DbTournamentParticipant)
        .filter_by(tournament_id=tournament_id)
        .order_by(
            DbTournamentParticipant.seed.asc().nullslast(),
            DbTournamentParticipant.created_at.asc(),
        )
    )
    if not include_dropped:
        stmt = stmt.filter(
            DbTournamentParticipant.status != ParticipantStatus.dropped.value
        )

    if not include_outside_field:
        stmt = filter_field(stmt, {tournament_id})

    db_participants = db.session.scalars(stmt).all()
    return [db_participant_to_model(item) for item in db_participants]


def find_db_tournament_for_party(
    party_id: PartyID, tournament_id: TournamentID
) -> DbTournament | None:
    return db.session.scalar(
        select(DbTournament).filter_by(id=tournament_id, party_id=party_id)
    )


def get_draft_tournament(
    party_id: PartyID, tournament_id: TournamentID, not_draft_message: str
) -> Result[Tournament, str]:
    """Return the tournament if it exists and is still a draft."""
    db_tournament = find_db_tournament_for_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    tournament = db_tournament_to_model(db_tournament)
    if tournament.status != TournamentStatus.draft:
        return Err(not_draft_message)

    return Ok(tournament)


def _db_stage_to_model_with_effective_status(
    db_stage: DbTournamentStage, *, tournament_status: str
) -> Stage:
    stage = db_stage_to_model(db_stage)
    if (
        tournament_status == TournamentStatus.draft.value
        and stage.status == StageStatus.live
    ):
        return replace(stage, status=StageStatus.draft)

    return stage


def get_user_active_participation_tournament_ids(
    party_id: PartyID, tournament_ids: set[TournamentID], user_id: UserID
) -> set[TournamentID]:
    if not tournament_ids:
        return set()

    direct_rows = db.session.scalars(
        select(DbTournamentParticipant.tournament_id)
        .join(
            DbTournament,
            DbTournamentParticipant.tournament_id == DbTournament.id,
        )
        .filter(DbTournament.party_id == party_id)
        .filter(DbTournamentParticipant.tournament_id.in_(tournament_ids))
        .filter(DbTournamentParticipant.user_id == user_id)
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    ).all()

    team_rows = db.session.scalars(
        select(DbTournamentParticipant.tournament_id)
        .join(
            DbTournamentTeamMember,
            DbTournamentTeamMember.participant_id == DbTournamentParticipant.id,
        )
        .join(
            DbTournament,
            DbTournamentParticipant.tournament_id == DbTournament.id,
        )
        .filter(DbTournament.party_id == party_id)
        .filter(DbTournamentParticipant.tournament_id.in_(tournament_ids))
        .filter(DbTournamentTeamMember.user_id == user_id)
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    ).all()

    return set(direct_rows).union(team_rows)
