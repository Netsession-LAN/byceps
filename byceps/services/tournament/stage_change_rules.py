"""
byceps.services.tournament.stage_change_rules
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Whether a stage may be changed right now.

In a draft, always: a change of format, structure or participant
source deletes the matches the stage already has. While the tournament
is running, only as long as nothing has been drawn in the stage (its
participant source, how many advance, its type). Once the tournament
is over, never (see `tournament_situation`).

The service and the forms ask the same function. The service locks the
tournament and finds the stage with `lock_tournament_and_find_stage`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbTournament, DbTournamentStage
from .models import StageID, TournamentID, TournamentStatus
from .stage_drawn import is_stage_drawn
from .stage_service_queries import stage_has_reported_results
from .tournament_situation import (
    check_action,
    lock_tournament_for,
    TournamentAction,
)


def get_stage_change_refusal(
    tournament_status: TournamentStatus,
    tournament_id: TournamentID,
    stage_id: StageID,
    stage_settings: dict[str, Any],
    *,
    participant_source_only: bool = False,
) -> str | None:
    """Return why the stage must not be changed now, or `None`."""
    situation_check = check_action(
        tournament_status, TournamentAction.change_stage
    )
    if situation_check.is_err():
        return situation_check.unwrap_err()

    if tournament_status == TournamentStatus.draft:
        return None

    if stage_has_reported_results(tournament_id, stage_id):
        return gettext(
            'This stage already has reported results. Reset the stage to '
            'change it.'
        )

    if is_stage_drawn(stage_id, stage_settings):
        return _get_drawn_message(participant_source_only)

    return None


def _get_drawn_message(participant_source_only: bool) -> str:
    if participant_source_only:
        return gettext(
            'The matches of this stage have already been generated. '
            'Reset the stage to change it.'
        )
    return gettext('Stages can only be changed in draft.')


def lock_tournament_and_find_stage(
    party_id: PartyID,
    tournament_id: TournamentID,
    stage_id: StageID,
    action: TournamentAction,
) -> Result[tuple[DbTournament, DbTournamentStage], str]:
    """Lock the tournament and return it with the stage, if the action
    is allowed in the tournament's situation."""
    lock_result = lock_tournament_for(party_id, tournament_id, action)
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    db_tournament = lock_result.unwrap()

    db_stage = db.session.scalar(
        select(DbTournamentStage).filter_by(
            id=stage_id, tournament_id=tournament_id
        )
    )
    if db_stage is None:
        return Err(gettext('Unknown stage.'))

    return Ok((db_tournament, db_stage))
