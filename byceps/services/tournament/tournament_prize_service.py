"""
byceps.services.tournament.tournament_prize_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Prizes per tournament and placement. They may be changed until the
tournament has been canceled, also after it has been completed.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .dbmodels import DbTournamentPrize
from .locks import lock_row, lock_tournament_shared
from .models import (
    RuleTemplateBodyFormat,
    TournamentID,
    TournamentPrize,
    TournamentPrizeID,
    TournamentStatus,
)
from .service_helpers import (
    db_tournament_prize_to_model,
)
from .tournament_situation import TournamentAction, check_action
from .unique_commit import commit_unless_taken


def create_tournament_prize(
    tournament_id: TournamentID,
    position: int,
    body_format: RuleTemplateBodyFormat,
    body: str,
) -> Result[TournamentPrize, str]:
    situation_check = _lock_tournament_for_prizes(tournament_id)
    if situation_check.is_err():
        return Err(situation_check.unwrap_err())

    check_result = _check_prize(tournament_id, position, body)
    if check_result.is_err():
        return Err(check_result.unwrap_err())
    normalized_body = check_result.unwrap()

    now = datetime.utcnow()
    db_prize = DbTournamentPrize(
        TournamentPrizeID(generate_uuid7()),
        tournament_id,
        position,
        body_format,
        normalized_body,
        now,
    )
    db.session.add(db_prize)
    commit_result = commit_unless_taken(
        lambda: _is_position_taken(tournament_id, position),
        _position_taken_message,
    )
    if commit_result.is_err():
        return Err(commit_result.unwrap_err())

    return Ok(db_tournament_prize_to_model(db_prize))


def update_tournament_prize(
    prize_id: TournamentPrizeID,
    position: int,
    body_format: RuleTemplateBodyFormat,
    body: str,
) -> Result[TournamentPrize, str]:
    lock_result = _lock_prize(prize_id)
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    db_prize = lock_result.unwrap()

    tournament_id = db_prize.tournament_id
    check_result = _check_prize(
        tournament_id, position, body, except_id=prize_id
    )
    if check_result.is_err():
        return Err(check_result.unwrap_err())
    normalized_body = check_result.unwrap()

    db_prize.position = position
    db_prize.body_format = body_format.value
    db_prize.body = normalized_body
    db_prize.updated_at = datetime.utcnow()
    # Read before the commit: the row may be deleted right after it.
    prize = db_tournament_prize_to_model(db_prize)

    commit_result = commit_unless_taken(
        lambda: _is_position_taken(tournament_id, position, except_id=prize_id),
        _position_taken_message,
    )
    if commit_result.is_err():
        return Err(commit_result.unwrap_err())

    return Ok(prize)


def _check_prize(
    tournament_id: TournamentID,
    position: int,
    body: str,
    *,
    except_id: TournamentPrizeID | None = None,
) -> Result[str, str]:
    """Check the placement and the description, and return the
    description without surrounding whitespace.
    """
    normalized_body = body.strip()
    if position < 1:
        return Err(gettext('The placement of the prize must be at least 1.'))
    if not normalized_body:
        return Err(gettext('Please enter a description for the prize.'))

    if _is_position_taken(tournament_id, position, except_id=except_id):
        return Err(_position_taken_message())

    return Ok(normalized_body)


def delete_tournament_prize(prize_id: TournamentPrizeID) -> Result[None, str]:
    lock_result = _lock_prize(prize_id)
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())

    db.session.delete(lock_result.unwrap())
    db.session.commit()

    return Ok(None)


def _lock_prize(prize_id: TournamentPrizeID) -> Result[DbTournamentPrize, str]:
    """Lock the tournament shared and check it, then lock the prize: a
    change or deletion at the same time comes before or after this one.
    """
    db_prize = _find_db_tournament_prize(prize_id)
    if db_prize is None:
        return Err(_unknown_prize_message())

    situation_check = _lock_tournament_for_prizes(db_prize.tournament_id)
    if situation_check.is_err():
        return Err(situation_check.unwrap_err())

    db_prize = lock_row(DbTournamentPrize, prize_id)
    if db_prize is None:
        return Err(_unknown_prize_message())

    return Ok(db_prize)


def _is_position_taken(
    tournament_id: TournamentID,
    position: int,
    *,
    except_id: TournamentPrizeID | None = None,
) -> bool:
    db_prize = db.session.scalar(
        select(DbTournamentPrize).filter_by(
            tournament_id=tournament_id, position=position
        )
    )
    return db_prize is not None and db_prize.id != except_id


def _position_taken_message() -> str:
    return gettext('There already is a prize for this placement.')


def _unknown_prize_message() -> str:
    return gettext('Unknown prize.')


def _lock_tournament_for_prizes(
    tournament_id: TournamentID,
) -> Result[None, str]:
    """Lock the tournament shared, then check that its prizes may be
    changed (not after it was canceled)."""
    db_tournament = lock_tournament_shared(tournament_id)
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    return check_action(
        TournamentStatus(db_tournament.status), TournamentAction.manage_prizes
    )


def find_tournament_prize(
    prize_id: TournamentPrizeID,
) -> TournamentPrize | None:
    db_prize = _find_db_tournament_prize(prize_id)
    if db_prize is None:
        return None

    return db_tournament_prize_to_model(db_prize)


def get_tournament_prizes_for_tournament(
    tournament_id: TournamentID,
) -> list[TournamentPrize]:
    db_prizes = db.session.scalars(
        select(DbTournamentPrize)
        .filter_by(tournament_id=tournament_id)
        .order_by(
            DbTournamentPrize.position.asc(),
            DbTournamentPrize.created_at.asc(),
        )
    ).all()

    return [db_tournament_prize_to_model(item) for item in db_prizes]


def _find_db_tournament_prize(
    prize_id: TournamentPrizeID,
) -> DbTournamentPrize | None:
    return db.session.get(DbTournamentPrize, prize_id)
