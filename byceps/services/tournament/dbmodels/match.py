"""
byceps.services.tournament.dbmodels.match
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.mutable import MutableDict
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import ForeignKey, UniqueConstraint
from sqlalchemy.types import UnicodeText, Uuid

from byceps.database import db
from byceps.services.tournament.models import (
    MatchID,
    MatchResultID,
    MatchSlotID,
    MatchState,
    ParticipantID,
    SourceOutcome,
    StageID,
    TournamentID,
)
from byceps.services.user.models import UserID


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
