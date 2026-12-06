"""
byceps.services.tournament.dbmodels.stage
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.mutable import MutableDict
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import ForeignKey, UniqueConstraint
from sqlalchemy.types import UnicodeText, Uuid

from byceps.database import db
from byceps.services.tournament.models import (
    StageID,
    StageStatus,
    StageType,
    TournamentID,
)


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
