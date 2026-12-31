"""
byceps.services.tournament.coin_service_settings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Coin settings: the party's coin configuration, the name of its coins
and the per ticket category coin amounts.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .coin_naming import get_coin_name_arguments, normalize_coin_names
from .dbmodels import (
    DbTournamentCoinSettings,
    DbTournamentTicketCategoryCoinSettings,
)
from .models import (
    CoinSettings,
    TicketCategoryCoinSettings,
)
from .service_helpers import (
    db_coin_settings_to_model,
    db_ticket_category_coin_settings_to_model,
)


def get_coin_settings(party_id: PartyID) -> CoinSettings:
    db_settings = db.session.get(DbTournamentCoinSettings, party_id)
    if db_settings is None:
        return _build_default_coin_settings(party_id)

    return db_coin_settings_to_model(db_settings)


def get_coin_name_arguments_for_party(party_id: PartyID) -> dict[str, str]:
    """Return the name of the party's coins as arguments for texts
    (see `coin_naming.get_coin_name_arguments`).
    """
    return get_coin_name_arguments(get_coin_settings(party_id))


def get_ticket_category_coin_settings_for_party(
    party_id: PartyID,
) -> list[TicketCategoryCoinSettings]:
    db_rows = db.session.scalars(
        select(DbTournamentTicketCategoryCoinSettings)
        .filter_by(party_id=party_id)
        .order_by(
            DbTournamentTicketCategoryCoinSettings.ticket_category_id.asc()
        )
    ).all()

    return [
        db_ticket_category_coin_settings_to_model(db_row) for db_row in db_rows
    ]


def configure_coin_settings(
    party_id: PartyID,
    initiator: User,
    *,
    enabled: bool,
    default_coin_amount: int,
    ticket_category_coin_amounts: dict[Any, int],
) -> Result[CoinSettings, str]:
    _ = initiator

    error = _validate_coin_amounts(
        default_coin_amount, ticket_category_coin_amounts
    )
    if error is not None:
        return Err(error)

    now = datetime.utcnow()
    _upsert_coin_settings_row(party_id, now, enabled, default_coin_amount)
    _sync_ticket_category_coin_rows(party_id, ticket_category_coin_amounts, now)

    db.session.commit()
    return Ok(get_coin_settings(party_id))


def configure_coin_names(
    party_id: PartyID, singular: str | None, plural: str | None
) -> Result[CoinSettings, str]:
    """Set the name of the party's coins; empty names mean the default."""
    names_result = normalize_coin_names(singular, plural)
    if names_result.is_err():
        return Err(names_result.unwrap_err())

    singular, plural = names_result.unwrap()

    now = datetime.utcnow()
    db_settings = db.session.get(DbTournamentCoinSettings, party_id)
    if db_settings is None:
        db_settings = DbTournamentCoinSettings(party_id, now)
        db.session.add(db_settings)

    db_settings.coin_name_singular = singular
    db_settings.coin_name_plural = plural
    db_settings.updated_at = now

    db.session.commit()
    return Ok(get_coin_settings(party_id))


def _validate_coin_amounts(
    default_coin_amount: int, ticket_category_coin_amounts: dict[Any, int]
) -> str | None:
    if default_coin_amount < 0:
        return gettext('The default coins must not be negative.')

    for amount in ticket_category_coin_amounts.values():
        if amount < 0:
            return gettext(
                'The coins per ticket category must not be negative.'
            )

    return None


def _upsert_coin_settings_row(
    party_id: PartyID, now: datetime, enabled: bool, default_coin_amount: int
) -> None:
    db_settings = db.session.get(DbTournamentCoinSettings, party_id)
    if db_settings is None:
        db_settings = DbTournamentCoinSettings(
            party_id,
            now,
            enabled=enabled,
            default_coin_amount=default_coin_amount,
        )
        db.session.add(db_settings)
    else:
        db_settings.enabled = enabled
        db_settings.default_coin_amount = default_coin_amount
        db_settings.updated_at = now


def _sync_ticket_category_coin_rows(
    party_id: PartyID,
    ticket_category_coin_amounts: dict[Any, int],
    now: datetime,
) -> None:
    existing_rows = {
        db_row.ticket_category_id: db_row
        for db_row in db.session.scalars(
            select(DbTournamentTicketCategoryCoinSettings).filter_by(
                party_id=party_id
            )
        ).all()
    }

    normalized_ids = set(ticket_category_coin_amounts.keys())

    for ticket_category_id, amount in ticket_category_coin_amounts.items():
        db_row = existing_rows.get(ticket_category_id)
        if db_row is None:
            db.session.add(
                DbTournamentTicketCategoryCoinSettings(
                    party_id,
                    ticket_category_id,
                    amount,
                    now,
                )
            )
            continue

        db_row.coin_amount = amount
        db_row.updated_at = now

    for ticket_category_id, db_row in existing_rows.items():
        if ticket_category_id not in normalized_ids:
            db.session.delete(db_row)


def validate_coin_cost(coin_cost: int) -> Result[None, str]:
    if coin_cost < 0:
        return Err(gettext('The coin cost must not be negative.'))

    return Ok(None)


def _build_default_coin_settings(party_id: PartyID) -> CoinSettings:
    now = datetime.utcnow()
    return CoinSettings(
        party_id=party_id,
        enabled=False,
        default_coin_amount=0,
        created_at=now,
        updated_at=now,
    )
