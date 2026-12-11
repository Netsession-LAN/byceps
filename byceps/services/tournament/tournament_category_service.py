"""
byceps.services.tournament.tournament_category_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Tournament categories (grouping of tournaments on the site).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext, lazy_gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.dbmodels import DbParty
from byceps.services.party.models import PartyID
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .dbmodels import (
    DbTournamentCategory,
)
from .models import (
    TournamentCategory,
    TournamentCategoryID,
)
from .service_helpers import (
    db_tournament_category_to_model,
)


DEFAULT_TOURNAMENT_CATEGORY_TITLE = lazy_gettext('General')


def create_tournament_category(
    party_id: PartyID, title: str
) -> Result[TournamentCategory, str]:
    normalized_title = title.strip()
    if not normalized_title:
        return Err(gettext('Please enter a title for the category.'))

    db_party = db.session.get(DbParty, party_id)
    if db_party is None:
        return Err(gettext('Unknown party.'))

    existing_db_category = db.session.scalar(
        select(DbTournamentCategory).filter_by(
            party_id=party_id, title=normalized_title
        )
    )
    if existing_db_category is not None:
        return Err(gettext('This category title already exists.'))

    db_category = DbTournamentCategory(
        TournamentCategoryID(generate_uuid7()),
        party_id,
        normalized_title,
    )
    db_party.tournament_categories.append(db_category)

    db.session.commit()
    return Ok(db_tournament_category_to_model(db_category))


def update_tournament_category(
    category_id: TournamentCategoryID, title: str
) -> Result[TournamentCategory, str]:
    db_category = _find_db_tournament_category(category_id)
    if db_category is None:
        return Err(_unknown_category_message())

    normalized_title = title.strip()
    if not normalized_title:
        return Err(gettext('Please enter a title for the category.'))

    existing_db_category = db.session.scalar(
        select(DbTournamentCategory).filter_by(
            party_id=db_category.party_id,
            title=normalized_title,
        )
    )
    if (
        existing_db_category is not None
        and existing_db_category.id != db_category.id
    ):
        return Err(gettext('This category title already exists.'))

    db_category.title = normalized_title
    db.session.commit()

    return Ok(db_tournament_category_to_model(db_category))


def move_tournament_category_up(
    category_id: TournamentCategoryID,
) -> Result[None, str]:
    return _move_tournament_category(
        category_id, -1, gettext('The category is already at the top.')
    )


def move_tournament_category_down(
    category_id: TournamentCategoryID,
) -> Result[None, str]:
    return _move_tournament_category(
        category_id, 1, gettext('The category is already at the bottom.')
    )


def _move_tournament_category(
    category_id: TournamentCategoryID, offset: int, at_edge_message: str
) -> Result[None, str]:
    db_category = _find_db_tournament_category(category_id)
    if db_category is None:
        return Err(_unknown_category_message())

    db_category_list = db_category.party.tournament_categories
    new_index = db_category.position - 1 + offset
    if not 0 <= new_index < len(db_category_list):
        return Err(at_edge_message)

    db_popped_category = db_category_list.pop(db_category.position - 1)
    db_category_list.insert(new_index, db_popped_category)

    db.session.commit()
    return Ok(None)


def find_tournament_category(
    category_id: TournamentCategoryID,
) -> TournamentCategory | None:
    db_category = _find_db_tournament_category(category_id)
    if db_category is None:
        return None

    return db_tournament_category_to_model(db_category)


def get_tournament_categories_for_party(
    party_id: PartyID,
) -> list[TournamentCategory]:
    db_categories = db.session.scalars(
        select(DbTournamentCategory)
        .filter_by(party_id=party_id)
        .order_by(DbTournamentCategory.position.asc())
    ).all()

    return [db_tournament_category_to_model(item) for item in db_categories]


def resolve_tournament_category_id_for_party(
    party_id: PartyID,
    category_id: TournamentCategoryID | None,
) -> Result[TournamentCategoryID, str]:
    if category_id is not None:
        db_category = db.session.scalar(
            select(DbTournamentCategory).filter_by(
                id=category_id,
                party_id=party_id,
            )
        )
        if db_category is None:
            return Err(_unknown_category_message())

        return Ok(db_category.id)

    db_category = _ensure_default_tournament_category_for_party(party_id)
    if db_category is None:
        return Err(gettext('Unknown party.'))

    return Ok(db_category.id)


def _ensure_default_tournament_category_for_party(
    party_id: PartyID,
) -> DbTournamentCategory | None:
    db_category = db.session.scalar(
        select(DbTournamentCategory)
        .filter_by(party_id=party_id)
        .order_by(DbTournamentCategory.position.asc())
    )
    if db_category is not None:
        return db_category

    db_party = db.session.get(DbParty, party_id)
    if db_party is None:
        return None

    db_category = DbTournamentCategory(
        TournamentCategoryID(generate_uuid7()),
        party_id,
        str(DEFAULT_TOURNAMENT_CATEGORY_TITLE),
    )
    db_party.tournament_categories.append(db_category)

    return db_category


def _find_db_tournament_category(
    category_id: TournamentCategoryID,
) -> DbTournamentCategory | None:
    return db.session.get(DbTournamentCategory, category_id)


def _unknown_category_message() -> str:
    return gettext('Unknown category.')
