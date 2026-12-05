"""
byceps.services.tournament.dbmodels
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.mutable import MutableDict
from sqlalchemy.ext.orderinglist import ordering_list
from sqlalchemy.orm import backref, Mapped, mapped_column, relationship
from sqlalchemy.schema import ForeignKey, Index, UniqueConstraint
from sqlalchemy.types import UnicodeText, Uuid

from byceps.database import db
from byceps.services.party.dbmodels import DbParty
from byceps.services.party.models import PartyID
from byceps.services.ticketing.dbmodels.category import DbTicketCategory
from byceps.services.ticketing.models.ticket import TicketCategoryID
from byceps.services.user.models import UserID

from .models import (
    AuditLogID,
    CheckinState,
    CoinChargeMode,
    CoinLedgerEntryID,
    CoinRefundPolicy,
    LogoAssetID,
    MatchID,
    MatchResultID,
    MatchSlotID,
    MatchState,
    ParticipantID,
    ParticipantStatus,
    ParticipantType,
    RegistrationID,
    RegistrationMode,
    RegistrationState,
    RuleTemplateBodyFormat,
    SourceOutcome,
    SponsorLogoAssetID,
    StageID,
    StageStatus,
    StageType,
    TeamMemberID,
    TeamMemberRole,
    TournamentAdminID,
    TournamentCategoryID,
    TournamentID,
    TournamentLogoAssetID,
    TournamentMode,
    TournamentPrizeID,
    TournamentRuleTemplateID,
    TournamentStatus,
)


class _UploadedAssetMixin:
    """Columns and constructor shared by the uploaded image tables."""

    party_id: Mapped[PartyID] = mapped_column(
        UnicodeText, ForeignKey('parties.id'), index=True
    )
    filename: Mapped[str] = mapped_column(UnicodeText)
    label: Mapped[str] = mapped_column(UnicodeText)
    uploaded_by_user_id: Mapped[UserID] = mapped_column(
        Uuid, ForeignKey('users.id'), index=True
    )
    created_at: Mapped[datetime]

    def __init__(
        self,
        asset_id,
        party_id: PartyID,
        filename: str,
        label: str,
        uploaded_by_user_id: UserID,
        created_at: datetime,
    ) -> None:
        self.id = asset_id
        self.party_id = party_id
        self.filename = filename
        self.label = label
        self.uploaded_by_user_id = uploaded_by_user_id
        self.created_at = created_at


class DbTournamentTeamLogoAsset(_UploadedAssetMixin, db.Model):
    __tablename__ = 'tournament_team_logo_assets'
    __table_args__ = (UniqueConstraint('party_id', 'filename'),)

    id: Mapped[LogoAssetID] = mapped_column(Uuid, primary_key=True)


class DbTournamentLogoAsset(_UploadedAssetMixin, db.Model):
    __tablename__ = 'tournament_logo_assets'
    __table_args__ = (UniqueConstraint('party_id', 'filename'),)

    id: Mapped[TournamentLogoAssetID] = mapped_column(Uuid, primary_key=True)


class DbTournamentSponsorLogoAsset(_UploadedAssetMixin, db.Model):
    __tablename__ = 'tournament_sponsor_logo_assets'
    __table_args__ = (UniqueConstraint('party_id', 'filename'),)

    id: Mapped[SponsorLogoAssetID] = mapped_column(Uuid, primary_key=True)
    target_url: Mapped[str | None] = mapped_column(UnicodeText)

    def __init__(
        self,
        logo_asset_id: SponsorLogoAssetID,
        party_id: PartyID,
        filename: str,
        label: str,
        target_url: str | None,
        uploaded_by_user_id: UserID,
        created_at: datetime,
    ) -> None:
        super().__init__(
            logo_asset_id,
            party_id,
            filename,
            label,
            uploaded_by_user_id,
            created_at,
        )
        self.target_url = target_url


class DbTournamentCategory(db.Model):
    __tablename__ = 'tournament_categories'
    __table_args__ = (UniqueConstraint('party_id', 'title'),)

    id: Mapped[TournamentCategoryID] = mapped_column(Uuid, primary_key=True)
    party_id: Mapped[PartyID] = mapped_column(
        UnicodeText, ForeignKey('parties.id'), index=True
    )
    party: Mapped[DbParty] = relationship(
        backref=backref(
            'tournament_categories',
            order_by='DbTournamentCategory.position',
            collection_class=ordering_list('position', count_from=1),
        ),
    )
    position: Mapped[int]
    title: Mapped[str] = mapped_column(UnicodeText)

    def __init__(
        self,
        category_id: TournamentCategoryID,
        party_id: PartyID,
        title: str,
    ) -> None:
        self.id = category_id
        self.party_id = party_id
        self.title = title


class DbTournamentCoinSettings(db.Model):
    __tablename__ = 'tournament_coin_settings'

    party_id: Mapped[PartyID] = mapped_column(
        UnicodeText, ForeignKey('parties.id'), primary_key=True
    )
    enabled: Mapped[bool] = mapped_column(default=False)
    default_coin_amount: Mapped[int] = mapped_column(default=0)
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


class DbTournamentRuleTemplate(db.Model):
    __tablename__ = 'tournament_rule_templates'
    __table_args__ = (UniqueConstraint('party_id', 'slug'),)

    id: Mapped[TournamentRuleTemplateID] = mapped_column(Uuid, primary_key=True)
    party_id: Mapped[PartyID] = mapped_column(
        UnicodeText, ForeignKey('parties.id'), index=True
    )
    slug: Mapped[str] = mapped_column(UnicodeText)
    title: Mapped[str] = mapped_column(UnicodeText)
    body_format: Mapped[str] = mapped_column(UnicodeText)
    body: Mapped[str] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]

    def __init__(
        self,
        rule_template_id: TournamentRuleTemplateID,
        party_id: PartyID,
        slug: str,
        title: str,
        body_format: RuleTemplateBodyFormat,
        body: str,
        created_at: datetime,
    ) -> None:
        self.id = rule_template_id
        self.party_id = party_id
        self.slug = slug
        self.title = title
        self.body_format = body_format.value
        self.body = body
        self.created_at = created_at
        self.updated_at = created_at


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


class DbTournamentStage(db.Model):
    __tablename__ = 'tournament_stages'
    __table_args__ = (UniqueConstraint('tournament_id', 'order_no'),)

    id: Mapped[StageID] = mapped_column(Uuid, primary_key=True)
    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid,
        ForeignKey('tournaments.id'),
        index=True,
    )
    order_no: Mapped[int]
    type: Mapped[str] = mapped_column(UnicodeText)
    name: Mapped[str] = mapped_column(UnicodeText)
    settings_json: Mapped[dict[str, Any]] = mapped_column(
        MutableDict.as_mutable(JSONB), default=dict
    )
    status: Mapped[str] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]

    def __init__(
        self,
        stage_id: StageID,
        tournament_id: TournamentID,
        order_no: int,
        type_: StageType,
        name: str,
        created_at: datetime,
        *,
        settings_json: dict[str, Any] | None = None,
        status: StageStatus = StageStatus.draft,
    ) -> None:
        self.id = stage_id
        self.tournament_id = tournament_id
        self.order_no = order_no
        self.type = type_.value
        self.name = name
        self.settings_json = settings_json or {}
        self.status = status.value
        self.created_at = created_at


class DbTournamentParticipant(db.Model):
    __tablename__ = 'tournament_participants'
    __table_args__ = (
        UniqueConstraint('tournament_id', 'invite_code'),
        Index(
            'tournament_participants_tournament_user_idx',
            'tournament_id',
            'user_id',
        ),
    )

    id: Mapped[ParticipantID] = mapped_column(Uuid, primary_key=True)
    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid,
        ForeignKey('tournaments.id'),
        index=True,
    )
    type: Mapped[str] = mapped_column(UnicodeText)
    user_id: Mapped[UserID | None] = mapped_column(Uuid, ForeignKey('users.id'))
    name: Mapped[str] = mapped_column(UnicodeText)
    logo_url: Mapped[str | None] = mapped_column(UnicodeText)
    manager_user_id: Mapped[UserID | None] = mapped_column(
        Uuid, ForeignKey('users.id')
    )
    checkin_state: Mapped[str] = mapped_column(UnicodeText)
    seed: Mapped[int | None]
    status: Mapped[str] = mapped_column(UnicodeText, index=True)
    invite_code: Mapped[str | None] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]

    def __init__(
        self,
        participant_id: ParticipantID,
        tournament_id: TournamentID,
        type_: ParticipantType,
        name: str,
        created_at: datetime,
        *,
        user_id: UserID | None = None,
        logo_url: str | None = None,
        manager_user_id: UserID | None = None,
        checkin_state: CheckinState = CheckinState.pending,
        seed: int | None = None,
        status: ParticipantStatus = ParticipantStatus.forming,
        invite_code: str | None = None,
    ) -> None:
        self.id = participant_id
        self.tournament_id = tournament_id
        self.type = type_.value
        self.user_id = user_id
        self.name = name
        self.logo_url = logo_url
        self.manager_user_id = manager_user_id
        self.checkin_state = checkin_state.value
        self.seed = seed
        self.status = status.value
        self.invite_code = invite_code
        self.created_at = created_at


class DbTournamentTeamMember(db.Model):
    __tablename__ = 'tournament_team_members'
    __table_args__ = (UniqueConstraint('participant_id', 'user_id'),)

    id: Mapped[TeamMemberID] = mapped_column(Uuid, primary_key=True)
    participant_id: Mapped[ParticipantID] = mapped_column(
        Uuid,
        ForeignKey('tournament_participants.id'),
        index=True,
    )
    user_id: Mapped[UserID] = mapped_column(
        Uuid, ForeignKey('users.id'), index=True
    )
    role: Mapped[str] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]

    def __init__(
        self,
        member_id: TeamMemberID,
        participant_id: ParticipantID,
        user_id: UserID,
        role: TeamMemberRole,
        created_at: datetime,
    ) -> None:
        self.id = member_id
        self.participant_id = participant_id
        self.user_id = user_id
        self.role = role.value
        self.created_at = created_at


class DbTournamentMatch(db.Model):
    __tablename__ = 'tournament_matches'
    __table_args__ = (UniqueConstraint('stage_id', 'round_no', 'match_no'),)

    id: Mapped[MatchID] = mapped_column(Uuid, primary_key=True)
    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid,
        ForeignKey('tournaments.id'),
        index=True,
    )
    stage_id: Mapped[StageID] = mapped_column(
        Uuid, ForeignKey('tournament_stages.id'), index=True
    )
    round_no: Mapped[int]
    match_no: Mapped[int]
    state: Mapped[str] = mapped_column(UnicodeText, index=True)
    scheduled_at: Mapped[datetime | None]
    reported_by_user_id: Mapped[UserID | None] = mapped_column(
        Uuid, ForeignKey('users.id')
    )
    confirmed_by_admin_id: Mapped[UserID | None] = mapped_column(
        Uuid, ForeignKey('users.id')
    )
    lock_version: Mapped[int] = mapped_column(default=0)
    confirmation_deadline_at: Mapped[datetime | None]
    settings_json: Mapped[dict[str, Any]] = mapped_column(
        MutableDict.as_mutable(JSONB), default=dict
    )
    dispute_reason_code: Mapped[str | None] = mapped_column(UnicodeText)
    dispute_comment: Mapped[str | None] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]

    def __init__(
        self,
        match_id: MatchID,
        tournament_id: TournamentID,
        stage_id: StageID,
        round_no: int,
        match_no: int,
        created_at: datetime,
        *,
        state: MatchState = MatchState.pending,
        scheduled_at: datetime | None = None,
        settings_json: dict[str, Any] | None = None,
    ) -> None:
        self.id = match_id
        self.tournament_id = tournament_id
        self.stage_id = stage_id
        self.round_no = round_no
        self.match_no = match_no
        self.state = state.value
        self.scheduled_at = scheduled_at
        self.reported_by_user_id = None
        self.confirmed_by_admin_id = None
        self.lock_version = 0
        self.confirmation_deadline_at = None
        self.settings_json = settings_json or {}
        self.dispute_reason_code = None
        self.dispute_comment = None
        self.created_at = created_at
        self.updated_at = created_at


class DbTournamentMatchSlot(db.Model):
    __tablename__ = 'tournament_match_slots'
    __table_args__ = (UniqueConstraint('match_id', 'slot_no'),)

    id: Mapped[MatchSlotID] = mapped_column(Uuid, primary_key=True)
    match_id: Mapped[MatchID] = mapped_column(
        Uuid, ForeignKey('tournament_matches.id'), index=True
    )
    slot_no: Mapped[int]
    participant_id: Mapped[ParticipantID | None] = mapped_column(
        Uuid, ForeignKey('tournament_participants.id')
    )
    source_match_slot_id: Mapped[MatchSlotID | None] = mapped_column(
        Uuid, ForeignKey('tournament_match_slots.id')
    )
    source_outcome: Mapped[str] = mapped_column(
        UnicodeText, default=SourceOutcome.winner.value
    )

    def __init__(
        self,
        slot_id: MatchSlotID,
        match_id: MatchID,
        slot_no: int,
        *,
        participant_id: ParticipantID | None = None,
        source_match_slot_id: MatchSlotID | None = None,
        source_outcome: SourceOutcome = SourceOutcome.winner,
    ) -> None:
        self.id = slot_id
        self.match_id = match_id
        self.slot_no = slot_no
        self.participant_id = participant_id
        self.source_match_slot_id = source_match_slot_id
        self.source_outcome = source_outcome.value


class DbTournamentMatchResult(db.Model):
    __tablename__ = 'tournament_match_results'

    id: Mapped[MatchResultID] = mapped_column(Uuid, primary_key=True)
    match_id: Mapped[MatchID] = mapped_column(
        Uuid,
        ForeignKey('tournament_matches.id'),
        unique=True,
        index=True,
    )
    winner_slot: Mapped[int | None]
    score_json: Mapped[dict[str, Any]] = mapped_column(
        MutableDict.as_mutable(JSONB), default=dict
    )
    ranking_json: Mapped[dict[str, Any]] = mapped_column(
        MutableDict.as_mutable(JSONB), default=dict
    )
    submitted_by_user_id: Mapped[UserID | None] = mapped_column(
        Uuid, ForeignKey('users.id')
    )
    confirmed_by_user_id: Mapped[UserID | None] = mapped_column(
        Uuid, ForeignKey('users.id')
    )
    confirmed_by_admin_id: Mapped[UserID | None] = mapped_column(
        Uuid, ForeignKey('users.id')
    )
    confirmation_comment: Mapped[str | None] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]

    def __init__(
        self,
        result_id: MatchResultID,
        match_id: MatchID,
        created_at: datetime,
        *,
        winner_slot: int | None = None,
        score_json: dict[str, Any] | None = None,
        ranking_json: dict[str, Any] | None = None,
        submitted_by_user_id: UserID | None = None,
    ) -> None:
        self.id = result_id
        self.match_id = match_id
        self.winner_slot = winner_slot
        self.score_json = score_json or {}
        self.ranking_json = ranking_json or {}
        self.submitted_by_user_id = submitted_by_user_id
        self.confirmed_by_user_id = None
        self.confirmed_by_admin_id = None
        self.confirmation_comment = None
        self.created_at = created_at
        self.updated_at = created_at


class DbTournamentMatchChatMessage(db.Model):
    __tablename__ = 'tournament_match_chat_messages'

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid,
        ForeignKey('tournaments.id'),
        index=True,
    )
    match_id: Mapped[MatchID] = mapped_column(
        Uuid, ForeignKey('tournament_matches.id'), index=True
    )
    actor_user_id: Mapped[UserID] = mapped_column(
        Uuid, ForeignKey('users.id'), index=True
    )
    body: Mapped[str] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]

    def __init__(
        self,
        message_id: UUID,
        tournament_id: TournamentID,
        match_id: MatchID,
        actor_user_id: UserID,
        body: str,
        created_at: datetime,
    ) -> None:
        self.id = message_id
        self.tournament_id = tournament_id
        self.match_id = match_id
        self.actor_user_id = actor_user_id
        self.body = body
        self.created_at = created_at


class DbTournamentResultReportReceipt(db.Model):
    __tablename__ = 'tournament_result_report_receipts'
    __table_args__ = (UniqueConstraint('match_id', 'idempotency_key'),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    match_id: Mapped[MatchID] = mapped_column(
        Uuid, ForeignKey('tournament_matches.id'), index=True
    )
    idempotency_key: Mapped[str] = mapped_column(UnicodeText)
    result_id: Mapped[MatchResultID] = mapped_column(
        Uuid, ForeignKey('tournament_match_results.id')
    )
    created_at: Mapped[datetime]

    def __init__(
        self,
        receipt_id: UUID,
        match_id: MatchID,
        idempotency_key: str,
        result_id: MatchResultID,
        created_at: datetime,
    ) -> None:
        self.id = receipt_id
        self.match_id = match_id
        self.idempotency_key = idempotency_key
        self.result_id = result_id
        self.created_at = created_at


class DbTournamentRegistration(db.Model):
    __tablename__ = 'tournament_registrations'
    __table_args__ = (UniqueConstraint('tournament_id', 'user_id'),)

    id: Mapped[RegistrationID] = mapped_column(Uuid, primary_key=True)
    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid,
        ForeignKey('tournaments.id'),
        index=True,
    )
    user_id: Mapped[UserID] = mapped_column(
        Uuid, ForeignKey('users.id'), index=True
    )
    state: Mapped[str] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]

    def __init__(
        self,
        registration_id: RegistrationID,
        tournament_id: TournamentID,
        user_id: UserID,
        state: RegistrationState,
        created_at: datetime,
    ) -> None:
        self.id = registration_id
        self.tournament_id = tournament_id
        self.user_id = user_id
        self.state = state.value
        self.created_at = created_at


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


class DbTournamentAuditLog(db.Model):
    __tablename__ = 'tournament_audit_log'

    id: Mapped[AuditLogID] = mapped_column(Uuid, primary_key=True)
    actor_user_id: Mapped[UserID | None] = mapped_column(
        Uuid, ForeignKey('users.id')
    )
    object_type: Mapped[str] = mapped_column(UnicodeText)
    object_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    action: Mapped[str] = mapped_column(UnicodeText, index=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(
        MutableDict.as_mutable(JSONB), default=dict
    )
    created_at: Mapped[datetime]

    def __init__(
        self,
        log_id: AuditLogID,
        object_type: str,
        object_id: UUID,
        action: str,
        created_at: datetime,
        *,
        actor_user_id: UserID | None = None,
        payload_json: dict[str, Any] | None = None,
    ) -> None:
        self.id = log_id
        self.actor_user_id = actor_user_id
        self.object_type = object_type
        self.object_id = object_id
        self.action = action
        self.payload_json = payload_json or {}
        self.created_at = created_at


class DbTournamentApiRequestMetric(db.Model):
    __tablename__ = 'tournament_api_request_metrics'

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    party_id: Mapped[PartyID | None] = mapped_column(UnicodeText, index=True)
    endpoint: Mapped[str] = mapped_column(UnicodeText, index=True)
    method: Mapped[str] = mapped_column(UnicodeText)
    status_code: Mapped[int]
    duration_ms: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(index=True)

    def __init__(
        self,
        metric_id: UUID,
        endpoint: str,
        method: str,
        status_code: int,
        duration_ms: int,
        created_at: datetime,
        *,
        party_id: PartyID | None = None,
    ) -> None:
        self.id = metric_id
        self.party_id = party_id
        self.endpoint = endpoint
        self.method = method
        self.status_code = status_code
        self.duration_ms = duration_ms
        self.created_at = created_at
