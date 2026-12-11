"""
byceps.services.tournament.coin_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Coins: settings, balances, manual adjustments, charges and refunds for tournament registrations.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.ticketing import ticket_service
from byceps.services.user.models import User, UserID
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .coin_naming import get_coin_name_arguments
from .coin_service_settings import (
    configure_coin_names as configure_coin_names,
    configure_coin_settings as configure_coin_settings,
    get_coin_name_arguments_for_party,
    get_coin_settings,
    get_ticket_category_coin_settings_for_party,
    validate_coin_cost as validate_coin_cost,
)
from .dbmodels import (
    DbTournamentCoinLedgerEntry,
    DbTournamentMatch,
    DbTournamentStage,
)
from .models import (
    CoinLedgerEntry,
    CoinLedgerEntryID,
    CoinLedgerEntryKind,
    CoinRefundPolicy,
    MatchState,
    Tournament,
    TournamentStatus,
    UserCoinBalance,
)
from .registration_locks import lock_user_coins
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
    db_coin_ledger_entry_to_model,
)
from .team_coins_and_readiness import (
    get_unrefunded_registration_coins,
)


def get_user_coin_balance(
    party_id: PartyID, user_id: UserID
) -> UserCoinBalance:
    ticket_coin_amount = _get_ticket_coin_amount_for_user(party_id, user_id)
    manual_adjustment_amount = _get_manual_coin_adjustment_amount_for_user(
        party_id, user_id
    )
    registration_delta_amount = _get_registration_coin_delta_amount_for_user(
        party_id, user_id
    )

    return UserCoinBalance(
        party_id=party_id,
        user_id=user_id,
        ticket_coin_amount=ticket_coin_amount,
        manual_adjustment_amount=manual_adjustment_amount,
        registration_delta_amount=registration_delta_amount,
        available_coins=(
            ticket_coin_amount
            + manual_adjustment_amount
            + registration_delta_amount
        ),
    )


def get_recent_coin_ledger_entries_for_user(
    party_id: PartyID, user_id: UserID, *, limit: int = 10
) -> list[CoinLedgerEntry]:
    db_rows = db.session.scalars(
        select(DbTournamentCoinLedgerEntry)
        .filter_by(party_id=party_id, user_id=user_id)
        .order_by(DbTournamentCoinLedgerEntry.created_at.desc())
        .limit(limit)
    ).all()

    return [db_coin_ledger_entry_to_model(db_row) for db_row in db_rows]


def _get_negative_balance_message(party_id: PartyID) -> str:
    return gettext(
        'The %(coin)s balance must not become negative.',
        **get_coin_name_arguments_for_party(party_id),
    )


def adjust_user_coins(
    party_id: PartyID,
    user_id: UserID,
    amount_delta: int,
    note: str,
    initiator: User,
) -> Result[UserCoinBalance, str]:
    if amount_delta == 0:
        return Err(gettext('The amount must not be 0.'))
    if (
        get_user_coin_balance(party_id, user_id).available_coins + amount_delta
        < 0
    ):
        return Err(_get_negative_balance_message(party_id))

    note_clean = note.strip() or None
    now = datetime.utcnow()
    db.session.add(
        DbTournamentCoinLedgerEntry(
            CoinLedgerEntryID(generate_uuid7()),
            party_id,
            user_id,
            amount_delta,
            CoinLedgerEntryKind.admin_adjustment.value,
            now,
            note=note_clean,
            created_by_user_id=initiator.id,
        )
    )

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='user', object_id=user_id),
        action='coin_balance_adjusted',
        payload={
            'party_id': party_id,
            'user_id': str(user_id),
            'amount_delta': amount_delta,
            'note': note_clean,
        },
        created_at=now,
    )

    db.session.commit()
    return Ok(get_user_coin_balance(party_id, user_id))


def is_tournament_coin_refund_available(tournament: Tournament) -> bool:
    if tournament.status in {
        TournamentStatus.closed,
        TournamentStatus.canceled,
    }:
        return False

    if tournament.coin_refund_policy == CoinRefundPolicy.until_tournament_end:
        return True

    first_stage_id = db.session.scalar(
        select(DbTournamentStage.id)
        .filter_by(tournament_id=tournament.id)
        .order_by(DbTournamentStage.order_no.asc())
        .limit(1)
    )
    if first_stage_id is None:
        return True

    round_one_match_count = db.session.scalar(
        select(db.func.count(DbTournamentMatch.id)).filter_by(
            tournament_id=tournament.id,
            stage_id=first_stage_id,
            round_no=1,
        )
    )
    if not round_one_match_count:
        return True

    completed_round_one_match_count = db.session.scalar(
        select(db.func.count(DbTournamentMatch.id)).filter_by(
            tournament_id=tournament.id,
            stage_id=first_stage_id,
            round_no=1,
            state=MatchState.completed.value,
        )
    )

    return int(completed_round_one_match_count or 0) < int(
        round_one_match_count or 0
    )


def _get_ticket_coin_amount_for_user(party_id: PartyID, user_id: UserID) -> int:
    coin_settings = get_coin_settings(party_id)
    tickets = ticket_service.get_tickets_used_by_user(user_id, party_id)
    if not tickets:
        return 0

    amount_by_category_id = {
        item.ticket_category_id: item.coin_amount
        for item in get_ticket_category_coin_settings_for_party(party_id)
    }

    return max(
        amount_by_category_id.get(
            ticket.category_id, coin_settings.default_coin_amount
        )
        for ticket in tickets
    )


def _get_manual_coin_adjustment_amount_for_user(
    party_id: PartyID, user_id: UserID
) -> int:
    amount = db.session.scalar(
        select(
            db.func.coalesce(
                db.func.sum(DbTournamentCoinLedgerEntry.amount_delta), 0
            )
        ).filter_by(
            party_id=party_id,
            user_id=user_id,
            kind=CoinLedgerEntryKind.admin_adjustment.value,
        )
    )
    return int(amount or 0)


def _get_registration_coin_delta_amount_for_user(
    party_id: PartyID, user_id: UserID
) -> int:
    amount = db.session.scalar(
        select(
            db.func.coalesce(
                db.func.sum(DbTournamentCoinLedgerEntry.amount_delta), 0
            )
        )
        .filter_by(party_id=party_id, user_id=user_id)
        .filter(
            DbTournamentCoinLedgerEntry.kind.in_(
                [
                    CoinLedgerEntryKind.tournament_registration_charge.value,
                    CoinLedgerEntryKind.tournament_registration_refund.value,
                ]
            )
        )
    )
    return int(amount or 0)


@dataclass(frozen=True, kw_only=True)
class CoinLedgerEntryDraft:
    """The values of a coin ledger entry to append."""

    party_id: PartyID
    user_id: UserID
    amount_delta: int
    kind: CoinLedgerEntryKind
    created_at: datetime
    reference_type: str | None = None
    reference_id: str | None = None
    note: str | None = None
    created_by_user_id: UserID | None = None


def append_coin_ledger_entry(entry: CoinLedgerEntryDraft) -> None:
    db.session.add(
        DbTournamentCoinLedgerEntry(
            CoinLedgerEntryID(generate_uuid7()),
            entry.party_id,
            entry.user_id,
            entry.amount_delta,
            entry.kind.value,
            entry.created_at,
            reference_type=entry.reference_type,
            reference_id=entry.reference_id,
            note=entry.note,
            created_by_user_id=entry.created_by_user_id,
        )
    )


def charge_coins_for_tournament_registration(
    party_id: PartyID,
    tournament: Tournament,
    user_id: UserID,
    *,
    created_by_user_id: UserID | None = None,
) -> Result[None, str]:
    coin_settings = get_coin_settings(party_id)
    if not coin_settings.enabled or tournament.coin_cost <= 0:
        return Ok(None)

    lock_user_coins(user_id)  # simultaneous charges must not overdraw
    balance = get_user_coin_balance(party_id, user_id)
    if balance.available_coins < tournament.coin_cost:
        return Err(
            gettext(
                'Not enough %(coins)s. Required: %(required)s, available: %(available)s.',
                required=tournament.coin_cost,
                available=balance.available_coins,
                **get_coin_name_arguments(coin_settings),
            )
        )

    append_coin_ledger_entry(
        CoinLedgerEntryDraft(
            party_id=party_id,
            user_id=user_id,
            amount_delta=-tournament.coin_cost,
            kind=CoinLedgerEntryKind.tournament_registration_charge,
            created_at=datetime.utcnow(),
            reference_type='tournament',
            reference_id=str(tournament.id),
            note=tournament.title,
            created_by_user_id=created_by_user_id,
        ),
    )
    return Ok(None)


def refund_coins_for_tournament_registration_if_available(
    party_id: PartyID,
    tournament: Tournament,
    user_id: UserID,
    *,
    created_by_user_id: UserID | None = None,
) -> None:
    coin_settings = get_coin_settings(party_id)
    if not coin_settings.enabled or tournament.coin_cost <= 0:
        return

    paid = get_unrefunded_registration_coins(party_id, user_id, tournament.id)
    if not paid or not is_tournament_coin_refund_available(tournament):
        return

    append_coin_ledger_entry(
        CoinLedgerEntryDraft(
            party_id=party_id,
            user_id=user_id,
            amount_delta=paid,
            kind=CoinLedgerEntryKind.tournament_registration_refund,
            created_at=datetime.utcnow(),
            reference_type='tournament',
            reference_id=str(tournament.id),
            note=tournament.title,
            created_by_user_id=created_by_user_id,
        ),
    )
