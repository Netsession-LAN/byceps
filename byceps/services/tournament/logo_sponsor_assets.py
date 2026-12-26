"""
byceps.services.tournament.logo_sponsor_assets
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Sponsor logo assets.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .dbmodels import (
    DbTournament,
    DbTournamentSponsorLogoAsset,
)
from .locks import lock_row
from .logo_asset_files import (
    _get_asset_choices,
    _unlink_file_if_exists,
    _upload_asset_image,
    AssetImageKind,
    AssetImageUpload,
)
from .logo_common import (
    _get_sponsor_logo_directory_path,
    _normalize_label,
    _to_sponsor_logo_url_path,
    MAXIMUM_BANNER_DIMENSIONS,
)
from .models import (
    LogoUpload,
    SponsorLogoAsset,
    SponsorLogoAssetID,
)
from .sponsor_link import normalize_target_url


SPONSOR_LOGO_KIND = AssetImageKind(
    db_class=DbTournamentSponsorLogoAsset,
    asset_id_factory=lambda: SponsorLogoAssetID(generate_uuid7()),
    to_url_path=_to_sponsor_logo_url_path,
    get_directory_path=_get_sponsor_logo_directory_path,
    max_dimensions=MAXIMUM_BANNER_DIMENSIONS,
    force_square=False,
)


def upload_sponsor_logo_image(
    party_id: PartyID,
    uploaded_by: User,
    logo_upload: LogoUpload,
    *,
    target_url: str | None = None,
) -> Result[str, str]:
    return _upload_asset_image(
        SPONSOR_LOGO_KIND,
        AssetImageUpload(
            party_id=party_id,
            uploaded_by=uploaded_by,
            stream=logo_upload.stream,
            label=logo_upload.label,
            target_url=target_url,
            original_filename=logo_upload.original_filename,
        ),
    )


def get_sponsor_logo_choices() -> list[tuple[str, str]]:
    return _get_asset_choices(
        db_class=DbTournamentSponsorLogoAsset,
        to_url_path=_to_sponsor_logo_url_path,
        asset_directory_name='sponsor_logos',
    )


def get_sponsor_logo_assets() -> list[SponsorLogoAsset]:
    db_assets = db.session.scalars(
        select(DbTournamentSponsorLogoAsset).order_by(
            DbTournamentSponsorLogoAsset.label.asc()
        )
    ).all()

    return [
        SponsorLogoAsset(
            id=db_asset.id,
            party_id=db_asset.party_id,
            filename=db_asset.filename,
            label=db_asset.label,
            url_path=_to_sponsor_logo_url_path(
                db_asset.party_id, db_asset.filename
            ),
            target_url=db_asset.target_url,
            uploaded_by_user_id=db_asset.uploaded_by_user_id,
            created_at=db_asset.created_at,
        )
        for db_asset in db_assets
    ]


def find_sponsor_logo_asset(
    logo_asset_id: SponsorLogoAssetID,
) -> SponsorLogoAsset | None:
    db_asset = db.session.get(DbTournamentSponsorLogoAsset, logo_asset_id)
    if db_asset is None:
        return None

    return SponsorLogoAsset(
        id=db_asset.id,
        party_id=db_asset.party_id,
        filename=db_asset.filename,
        label=db_asset.label,
        url_path=_to_sponsor_logo_url_path(
            db_asset.party_id, db_asset.filename
        ),
        target_url=db_asset.target_url,
        uploaded_by_user_id=db_asset.uploaded_by_user_id,
        created_at=db_asset.created_at,
    )


def set_sponsor_logo_label(
    logo_asset_id: SponsorLogoAssetID,
    actor: User,
    label: str,
    target_url: str | None = None,
) -> Result[SponsorLogoAsset, str]:
    # Locked: a change or deletion at the same time comes before or
    # after this one.
    db_asset = lock_row(DbTournamentSponsorLogoAsset, logo_asset_id)
    if db_asset is None:
        return Err(gettext('Unknown sponsor logo.'))

    normalized_label = _normalize_label(label)
    if normalized_label is None:
        return Err(gettext('The logo name must not be empty.'))

    db_asset.label = normalized_label
    db_asset.target_url = normalize_target_url(target_url)
    db_asset.uploaded_by_user_id = actor.id
    # Read before the commit: the row may be deleted right after it.
    asset = SponsorLogoAsset(
        id=db_asset.id,
        party_id=db_asset.party_id,
        filename=db_asset.filename,
        label=db_asset.label,
        url_path=_to_sponsor_logo_url_path(
            db_asset.party_id, db_asset.filename
        ),
        target_url=db_asset.target_url,
        uploaded_by_user_id=db_asset.uploaded_by_user_id,
        created_at=db_asset.created_at,
    )
    db.session.commit()

    return Ok(asset)


def delete_sponsor_logo_asset(
    logo_asset_id: SponsorLogoAssetID,
) -> Result[None, str]:
    # Locked: a change or deletion at the same time comes before or
    # after this one.
    db_asset = lock_row(DbTournamentSponsorLogoAsset, logo_asset_id)
    if db_asset is None:
        return Err(gettext('Unknown sponsor logo.'))

    logo_url = _to_sponsor_logo_url_path(db_asset.party_id, db_asset.filename)
    usage_count = len(
        db.session.scalars(
            select(DbTournament.id).filter_by(sponsor_logo_url=logo_url)
        ).all()
    )
    if usage_count > 0:
        return Err(
            gettext(
                'The logo is used by %(count)s sponsored tournament(s) and cannot be deleted.',
                count=usage_count,
            )
        )

    file_path = (
        _get_sponsor_logo_directory_path(db_asset.party_id) / db_asset.filename
    )
    db.session.delete(db_asset)
    db.session.commit()
    _unlink_file_if_exists(file_path)
    return Ok(None)


def is_known_sponsor_logo_url(logo_url_path: str) -> bool:
    return logo_url_path in {
        url_path for url_path, _ in get_sponsor_logo_choices()
    }
