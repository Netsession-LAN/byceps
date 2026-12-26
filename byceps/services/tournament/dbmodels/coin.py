"""
byceps.services.tournament.dbmodels.coin
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import ForeignKey
from sqlalchemy.types import UnicodeText, Uuid

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.ticketing.dbmodels.category import DbTicketCategory
from byceps.services.ticketing.models.ticket import TicketCategoryID
from byceps.services.tournament.models import CoinLedgerEntryID
from byceps.services.user.models import UserID


class DbTournamentCoinSettings(db.Model):
    __tablename__ = 'tournament_coin_settings'

    party_id: Mapped[PartyID] = mapped_column(
        UnicodeText, ForeignKey('parties.id'), primary_key=True
    )
    enabled: Mapped[bool] = mapped_column(default=False)
    default_coin_amount: Mapped[int] = mapped_column(default=0)
    coin_name_singular: Mapped[str | None] = mapped_column(UnicodeText)
    coin_name_plural: Mapped[str | None] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]

    def __init__(
        self,
        party_id: PartyID,
        created_at: datetime,
        *,
        enabled: bool = False,
        default_coin_amount: int = 0,
    ) -> None:
        self.party_id = party_id
        self.enabled = enabled
        self.default_coin_amount = default_coin_amount
        self.created_at = created_at
        self.updated_at = created_at


class DbTournamentTicketCategoryCoinSettings(db.Model):
    __tablename__ = 'tournament_ticket_category_coin_settings'

    party_id: Mapped[PartyID] = mapped_column(
        UnicodeText, ForeignKey('parties.id'), primary_key=True
    )
    ticket_category_id: Mapped[TicketCategoryID] = mapped_column(
        Uuid,
        ForeignKey('ticket_categories.id'),
        primary_key=True,
    )
    ticket_category: Mapped[DbTicketCategory] = relationship()
    coin_amount: Mapped[int]
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]

    def __init__(
        self,
        party_id: PartyID,
        ticket_category_id: TicketCategoryID,
        coin_amount: int,
        created_at: datetime,
    ) -> None:
        self.party_id = party_id
        self.ticket_category_id = ticket_category_id
        self.coin_amount = coin_amount
        self.created_at = created_at
        self.updated_at = created_at


class DbTournamentCoinLedgerEntry(db.Model):
    __tablename__ = 'tournament_coin_ledger'

    id: Mapped[CoinLedgerEntryID] = mapped_column(Uuid, primary_key=True)
    party_id: Mapped[PartyID] = mapped_column(
        UnicodeText, ForeignKey('parties.id'), index=True
    )
    user_id: Mapped[UserID] = mapped_column(
        Uuid, ForeignKey('users.id'), index=True
    )
    amount_delta: Mapped[int]
    kind: Mapped[str] = mapped_column(UnicodeText, index=True)
    reference_type: Mapped[str | None] = mapped_column(UnicodeText)
    reference_id: Mapped[str | None] = mapped_column(UnicodeText)
    note: Mapped[str | None] = mapped_column(UnicodeText)
    created_by_user_id: Mapped[UserID | None] = mapped_column(
        Uuid, ForeignKey('users.id')
    )
    created_at: Mapped[datetime]

    def __init__(
        self,
        entry_id: CoinLedgerEntryID,
        party_id: PartyID,
        user_id: UserID,
        amount_delta: int,
        kind: str,
        created_at: datetime,
        *,
        reference_type: str | None = None,
        reference_id: str | None = None,
        note: str | None = None,
        created_by_user_id: UserID | None = None,
    ) -> None:
        self.id = entry_id
        self.party_id = party_id
        self.user_id = user_id
        self.amount_delta = amount_delta
        self.kind = kind
        self.reference_type = reference_type
        self.reference_id = reference_id
        self.note = note
        self.created_by_user_id = created_by_user_id
        self.created_at = created_at
