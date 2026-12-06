"""
byceps.services.tournament.dbmodels.audit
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
from sqlalchemy.schema import ForeignKey
from sqlalchemy.types import UnicodeText, Uuid

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.models import AuditLogID
from byceps.services.user.models import UserID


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
