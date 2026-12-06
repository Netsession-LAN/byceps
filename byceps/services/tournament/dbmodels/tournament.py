"""
byceps.services.tournament.dbmodels.tournament
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import ForeignKey, UniqueConstraint
from sqlalchemy.types import UnicodeText, Uuid

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
    RegistrationMode,
    RuleTemplateBodyFormat,
    TournamentAdminID,
    TournamentCategoryID,
    TournamentID,
    TournamentMode,
    TournamentPrizeID,
    TournamentStatus,
)
from byceps.services.user.models import UserID

from .category import DbTournamentCategory


class DbTournamentPrize(db.Model):
    __tablename__ = 'tournament_prizes'
    __table_args__ = (UniqueConstraint('tournament_id', 'position'),)

    id: Mapped[TournamentPrizeID] = mapped_column(Uuid, primary_key=True)
    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid,
        ForeignKey('tournaments.id', ondelete='CASCADE'),
        index=True,
    )
    position: Mapped[int]
    body_format: Mapped[str] = mapped_column(UnicodeText)
    body: Mapped[str] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]

    def __init__(
        self,
        prize_id: TournamentPrizeID,
        tournament_id: TournamentID,
        position: int,
        body_format: RuleTemplateBodyFormat,
        body: str,
        created_at: datetime,
    ) -> None:
        self.id = prize_id
        self.tournament_id = tournament_id
        self.position = position
        self.body_format = body_format.value
        self.body = body
        self.created_at = created_at
        self.updated_at = created_at


class DbTournament(db.Model):
    __tablename__ = 'tournaments'
    __table_args__ = (UniqueConstraint('party_id', 'slug'),)

    id: Mapped[TournamentID] = mapped_column(Uuid, primary_key=True)
    party_id: Mapped[PartyID] = mapped_column(
        UnicodeText, ForeignKey('parties.id'), index=True
    )
    category_id: Mapped[TournamentCategoryID] = mapped_column(
        Uuid,
        ForeignKey('tournament_categories.id'),
        index=True,
        nullable=False,
    )
    category: Mapped[DbTournamentCategory] = relationship()
    slug: Mapped[str] = mapped_column(UnicodeText)
    title: Mapped[str] = mapped_column(UnicodeText)
    subtitle: Mapped[str | None] = mapped_column(UnicodeText)
    logo_url: Mapped[str | None] = mapped_column(UnicodeText)
    is_sponsored: Mapped[bool]
    sponsor_logo_url: Mapped[str | None] = mapped_column(UnicodeText)
    game: Mapped[str | None] = mapped_column(UnicodeText)
    mode: Mapped[str] = mapped_column(UnicodeText)
    status: Mapped[str] = mapped_column(UnicodeText, index=True)
    starts_at: Mapped[datetime | None]
    visible_on_site: Mapped[bool]
    registration_open: Mapped[bool]
    rules_page_slug: Mapped[str | None] = mapped_column(UnicodeText)
    registration_mode: Mapped[str] = mapped_column(UnicodeText)
    registration_deadline: Mapped[datetime | None]
    roster_lock_at: Mapped[datetime | None]
    checkin_open_at: Mapped[datetime | None]
    checkin_close_at: Mapped[datetime | None]
    team_size: Mapped[int | None]
    substitute_count: Mapped[int | None]
    participant_limit: Mapped[int | None]
    coin_cost: Mapped[int] = mapped_column(default=0)
    coin_refund_policy: Mapped[str] = mapped_column(UnicodeText)
    coin_charge_mode: Mapped[str] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]

    def __init__(
        self,
        tournament_id: TournamentID,
        party_id: PartyID,
        category_id: TournamentCategoryID,
        slug: str,
        title: str,
        mode: TournamentMode,
        status: TournamentStatus,
        registration_mode: RegistrationMode,
        created_at: datetime,
        *,
        subtitle: str | None = None,
        logo_url: str | None = None,
        is_sponsored: bool = False,
        sponsor_logo_url: str | None = None,
        game: str | None = None,
        starts_at: datetime | None = None,
        visible_on_site: bool = True,
        registration_open: bool = False,
        rules_page_slug: str | None = None,
        registration_deadline: datetime | None = None,
        roster_lock_at: datetime | None = None,
        checkin_open_at: datetime | None = None,
        checkin_close_at: datetime | None = None,
        team_size: int | None = None,
        substitute_count: int | None = None,
        participant_limit: int | None = None,
        coin_cost: int = 0,
        coin_refund_policy: CoinRefundPolicy = (
            CoinRefundPolicy.until_tournament_end
        ),
        coin_charge_mode: CoinChargeMode = CoinChargeMode.captain_only,
    ) -> None:
        self.id = tournament_id
        self.party_id = party_id
        self.category_id = category_id
        self.slug = slug
        self.title = title
        self.subtitle = subtitle
        self.logo_url = logo_url
        self.is_sponsored = is_sponsored
        self.sponsor_logo_url = sponsor_logo_url
        self.game = game
        self.mode = mode.value
        self.status = status.value
        self.starts_at = starts_at
        self.visible_on_site = visible_on_site
        self.registration_open = registration_open
        self.rules_page_slug = rules_page_slug
        self.registration_mode = registration_mode.value
        self.registration_deadline = registration_deadline
        self.roster_lock_at = roster_lock_at
        self.checkin_open_at = checkin_open_at
        self.checkin_close_at = checkin_close_at
        self.team_size = team_size
        self.substitute_count = substitute_count
        self.participant_limit = participant_limit
        self.coin_cost = coin_cost
        self.coin_refund_policy = coin_refund_policy.value
        self.coin_charge_mode = coin_charge_mode.value
        self.created_at = created_at
        self.updated_at = created_at


class DbTournamentAdmin(db.Model):
    __tablename__ = 'tournament_admins'
    __table_args__ = (UniqueConstraint('tournament_id', 'user_id'),)

    id: Mapped[TournamentAdminID] = mapped_column(Uuid, primary_key=True)
    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid,
        ForeignKey('tournaments.id', ondelete='CASCADE'),
        index=True,
    )
    user_id: Mapped[UserID] = mapped_column(
        Uuid, ForeignKey('users.id', ondelete='CASCADE'), index=True
    )
    created_at: Mapped[datetime]

    def __init__(
        self,
        tournament_admin_id: TournamentAdminID,
        tournament_id: TournamentID,
        user_id: UserID,
        created_at: datetime,
    ) -> None:
        self.id = tournament_admin_id
        self.tournament_id = tournament_id
        self.user_id = user_id
        self.created_at = created_at
