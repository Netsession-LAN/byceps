"""
byceps.services.tournament.divisions.division_stages
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A division is played by one stage, and a stage plays at most one
division. The stage then draws the participants of its division only
(see `hooks`).

Only a stage that takes its participants from the whole field can play
a division, and only as long as nothing has been drawn into it or into
the stage the division had before.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.dbmodels import DbTournamentStage
from byceps.services.tournament.locks import lock_stage
from byceps.services.tournament.models import (
    AuditObject,
    StageID,
    TournamentID,
)
from byceps.services.tournament.service_helpers import append_audit_log
from byceps.services.tournament.tournament_situation import TournamentAction
from byceps.services.tournament.unique_commit import commit_unless_taken
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbTournamentDivision
from .division_queries import is_stage_drawn
from .division_locks import lock_division_of_tournament
from .models import DivisionID


_WHOLE_FIELD_MODES = frozenset({None, '', 'tournament'})


def set_division_stage(
    party_id: PartyID,
    tournament_id: TournamentID,
    division_id: DivisionID,
    stage_id: StageID | None,
    initiator: User,
) -> Result[None, str]:
    """Let the stage play the division (`None`: no stage)."""
    lock_result = lock_division_of_tournament(
        party_id, tournament_id, division_id, TournamentAction.change_stage
    )
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    db_division = lock_result.unwrap()

    if db_division.stage_id == stage_id:
        db.session.rollback()
        return Ok(None)

    check_result = _check_stages(tournament_id, db_division, stage_id)
    if check_result.is_err():
        db.session.rollback()
        return check_result

    db_division.stage_id = stage_id
    _log(initiator, db_division)
    return commit_unless_taken(
        lambda: _is_stage_taken(stage_id, division_id),
        _stage_taken_message,
    )


def _check_stages(
    tournament_id: TournamentID,
    db_division: DbTournamentDivision,
    stage_id: StageID | None,
) -> Result[None, str]:
    if is_stage_drawn(db_division.stage_id):
        return Err(
            gettext(
                'The stage of this division has been drawn. It cannot be '
                'changed any more.'
            )
        )
    if stage_id is None:
        return Ok(None)
    return _check_new_stage(tournament_id, db_division.id, stage_id)


def _check_new_stage(
    tournament_id: TournamentID, division_id: DivisionID, stage_id: StageID
) -> Result[None, str]:
    db_stage = lock_stage(stage_id)
    if db_stage is None or db_stage.tournament_id != tournament_id:
        return Err(gettext('Unknown stage.'))
    settings = db_stage.settings_json or {}
    if settings.get('participant_source_mode') not in _WHOLE_FIELD_MODES:
        return Err(
            gettext(
                'Only a stage that takes its participants from the whole '
                'field can play a division.'
            )
        )
    if is_stage_drawn(stage_id):
        return Err(gettext('This stage has already been drawn.'))
    if _is_stage_taken(stage_id, division_id):
        return Err(_stage_taken_message())
    return Ok(None)


def _is_stage_taken(stage_id: StageID | None, division_id: DivisionID) -> bool:
    if stage_id is None:
        return False
    stmt = (
        select(DbTournamentDivision.id)
        .filter_by(stage_id=stage_id)
        .filter(DbTournamentDivision.id != division_id)
    )
    return db.session.scalar(select(stmt.exists())) or False


def _stage_taken_message() -> str:
    return gettext('This stage already plays another division.')


def get_whole_field_stages(tournament_id: TournamentID) -> list[tuple]:
    """Return (ID, name) of the stages that may play a division."""
    rows = db.session.execute(
        select(
            DbTournamentStage.id,
            DbTournamentStage.name,
            DbTournamentStage.settings_json,
        )
        .filter_by(tournament_id=tournament_id)
        .order_by(DbTournamentStage.order_no)
    ).all()
    return [
        (row.id, row.name)
        for row in rows
        if (row.settings_json or {}).get('participant_source_mode')
        in _WHOLE_FIELD_MODES
    ]


def _log(initiator: User, db_division: DbTournamentDivision) -> None:
    stage_id = db_division.stage_id
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='tournament', object_id=db_division.tournament_id
        ),
        action='division_stage_set',
        payload={
            'division_id': str(db_division.id),
            'stage_id': str(stage_id) if stage_id else None,
        },
        created_at=datetime.utcnow(),
    )
