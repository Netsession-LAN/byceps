"""
byceps.services.tournament.divisions.division_queries
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Read the divisions of a tournament and who plays in which one.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournamentParticipant,
    DbTournamentStage,
)
from byceps.services.tournament.models import (
    ParticipantID,
    StageID,
    TournamentID,
)
from byceps.services.tournament.stage_drawn import has_drawn_entrants
from byceps.services.tournament.tournament_queries import (
    ACTIVE_PARTICIPANT_STATUS_VALUES,
)

from .dbmodels import DbTournamentDivision, DbTournamentDivisionParticipant
from .models import Division, DivisionID


def to_division(db_division: DbTournamentDivision) -> Division:
    return Division(
        id=db_division.id,
        tournament_id=db_division.tournament_id,
        position=db_division.position,
        name=db_division.name,
        participant_limit=db_division.participant_limit,
        starts_at=db_division.starts_at,
        checkin_open_at=db_division.checkin_open_at,
        checkin_close_at=db_division.checkin_close_at,
        stage_id=db_division.stage_id,
    )


def get_divisions(tournament_id: TournamentID) -> list[Division]:
    """Return the divisions of the tournament, in their order."""
    db_divisions = db.session.scalars(
        select(DbTournamentDivision)
        .filter_by(tournament_id=tournament_id)
        .order_by(DbTournamentDivision.position)
    ).all()
    return [to_division(db_division) for db_division in db_divisions]


def find_division(
    tournament_id: TournamentID, division_id: DivisionID
) -> Division | None:
    db_division = db.session.get(DbTournamentDivision, division_id)
    if db_division is None or db_division.tournament_id != tournament_id:
        return None
    return to_division(db_division)


def find_division_for_stage(stage_id: StageID) -> Division | None:
    db_division = db.session.scalar(
        select(DbTournamentDivision).filter_by(stage_id=stage_id)
    )
    return to_division(db_division) if db_division is not None else None


def find_division_for_participant(
    participant_id: ParticipantID,
) -> Division | None:
    db_division = db.session.scalar(
        select(DbTournamentDivision)
        .join(
            DbTournamentDivisionParticipant,
            DbTournamentDivisionParticipant.division_id
            == DbTournamentDivision.id,
        )
        .filter(
            DbTournamentDivisionParticipant.participant_id == participant_id
        )
    )
    return to_division(db_division) if db_division is not None else None


def has_divisions(tournament_id: TournamentID) -> bool:
    return (
        db.session.scalar(
            select(
                select(DbTournamentDivision.id)
                .filter_by(tournament_id=tournament_id)
                .exists()
            )
        )
        or False
    )


def get_division_ids_by_participant(
    tournament_id: TournamentID,
) -> dict[ParticipantID, DivisionID]:
    """Return the division of each assigned participant."""
    rows = db.session.execute(
        select(
            DbTournamentDivisionParticipant.participant_id,
            DbTournamentDivisionParticipant.division_id,
        )
        .join(
            DbTournamentDivision,
            DbTournamentDivision.id
            == DbTournamentDivisionParticipant.division_id,
        )
        .filter(DbTournamentDivision.tournament_id == tournament_id)
    ).all()
    return {row.participant_id: row.division_id for row in rows}


def get_member_ids(division_id: DivisionID) -> set[ParticipantID]:
    """Return the active participants of the division."""
    return set(db.session.scalars(_select_active_members(division_id)).all())


def count_members(division_id: DivisionID) -> int:
    return db.session.scalar(
        select(func.count()).select_from(
            _select_active_members(division_id).subquery()
        )
    )


def _select_active_members(division_id: DivisionID):
    return (
        select(DbTournamentDivisionParticipant.participant_id)
        .join(
            DbTournamentParticipant,
            DbTournamentParticipant.id
            == DbTournamentDivisionParticipant.participant_id,
        )
        .filter(DbTournamentDivisionParticipant.division_id == division_id)
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    )


def is_division_drawn(division: Division) -> bool:
    """Return whether participants have been drawn into the stage of
    the division."""
    return is_stage_drawn(division.stage_id)


def is_stage_drawn(stage_id: StageID | None) -> bool:
    if stage_id is None:
        return False
    settings = db.session.scalar(
        select(DbTournamentStage.settings_json).filter_by(id=stage_id)
    )
    return has_drawn_entrants(stage_id, dict(settings or {}))
