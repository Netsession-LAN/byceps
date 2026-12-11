"""
byceps.services.tournament.tournament_prize_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Prizes per tournament and placement.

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

from .dbmodels import (
    DbTournament,
    DbTournamentPrize,
)
from .models import (
    RuleTemplateBodyFormat,
    TournamentID,
    TournamentPrize,
    TournamentPrizeID,
)
from .service_helpers import (
    db_tournament_prize_to_model,
)


def create_tournament_prize(
    tournament_id: TournamentID,
    position: int,
    body_format: RuleTemplateBodyFormat,
    body: str,
) -> Result[TournamentPrize, str]:
    db_tournament = db.session.get(DbTournament, tournament_id)
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    normalized_body = body.strip()
    if position < 1:
        return Err(gettext('The placement of the prize must be at least 1.'))
    if not normalized_body:
        return Err(gettext('Please enter a description for the prize.'))

    existing_db_prize = db.session.scalar(
        select(DbTournamentPrize).filter_by(
            tournament_id=tournament_id,
            position=position,
        )
    )
    if existing_db_prize is not None:
        return Err(gettext('There already is a prize for this placement.'))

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
    db.session.commit()

    return Ok(db_tournament_prize_to_model(db_prize))


def update_tournament_prize(
    prize_id: TournamentPrizeID,
    position: int,
    body_format: RuleTemplateBodyFormat,
    body: str,
) -> Result[TournamentPrize, str]:
    db_prize = _find_db_tournament_prize(prize_id)
    if db_prize is None:
        return Err(gettext('Unknown prize.'))

    normalized_body = body.strip()
    if position < 1:
        return Err(gettext('The placement of the prize must be at least 1.'))
    if not normalized_body:
        return Err(gettext('Please enter a description for the prize.'))

    existing_db_prize = db.session.scalar(
        select(DbTournamentPrize).filter_by(
            tournament_id=db_prize.tournament_id,
            position=position,
        )
    )
    if existing_db_prize is not None and existing_db_prize.id != db_prize.id:
        return Err(gettext('There already is a prize for this placement.'))

    db_prize.position = position
    db_prize.body_format = body_format.value
    db_prize.body = normalized_body
    db_prize.updated_at = datetime.utcnow()

    db.session.commit()
    return Ok(db_tournament_prize_to_model(db_prize))


def delete_tournament_prize(prize_id: TournamentPrizeID) -> Result[None, str]:
    db_prize = _find_db_tournament_prize(prize_id)
    if db_prize is None:
        return Err(gettext('Unknown prize.'))

    db.session.delete(db_prize)
    db.session.commit()

    return Ok(None)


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
