"""
byceps.services.tournament.dbmodels.logo
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import ForeignKey, UniqueConstraint
from sqlalchemy.types import UnicodeText, Uuid

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.models import (
    LogoAssetID,
    SponsorLogoAssetID,
    TournamentLogoAssetID,
)
from byceps.services.user.models import UserID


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
