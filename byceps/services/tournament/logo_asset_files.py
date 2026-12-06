"""
byceps.services.tournament.logo_asset_files
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Storing, listing and deleting the files of logo and image assets.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, BinaryIO
from uuid import UUID

from flask_babel import gettext
from sqlalchemy import select

from byceps.byceps_app import get_current_byceps_app
from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util import upload
from byceps.util.image.dimensions import Dimensions
from byceps.util.result import Err, Ok, Result

from .dbmodels import (
    DbTournamentSponsorLogoAsset,
)
from .logo_common import (
    _determine_logo_label,
    _label_from_filename,
    ALLOWED_IMAGE_TYPES,
    ALLOWED_SUFFIXES,
)
from .logo_image_preparation import prepare_logo_image
from .sponsor_link import normalize_target_url


@dataclass(frozen=True, kw_only=True)
class AssetImageKind:
    """How images of one asset kind are stored."""

    db_class: type
    asset_id_factory: Callable[[], UUID]
    to_url_path: Callable[[PartyID, str], str]
    get_directory_path: Callable[[PartyID], Path]
    max_dimensions: Dimensions
    force_square: bool


@dataclass(frozen=True, kw_only=True)
class AssetImageUpload:
    """An uploaded image and its metadata."""

    party_id: PartyID
    uploaded_by: User
    stream: BinaryIO
    label: str | None = None
    target_url: str | None = None
    original_filename: str | None = None


def _upload_asset_image(
    kind: AssetImageKind, asset_upload: AssetImageUpload
) -> Result[str, str]:
    prepare_result = prepare_logo_image(
        asset_upload.stream,
        ALLOWED_IMAGE_TYPES,
        kind.max_dimensions,
        force_square=kind.force_square,
    )
    if prepare_result.is_err():
        return Err(prepare_result.unwrap_err())

    image_type, stream = prepare_result.unwrap()

    party_id = asset_upload.party_id
    logo_asset_id = kind.asset_id_factory()
    filename = f'{logo_asset_id}.{image_type.name}'
    path = kind.get_directory_path(party_id) / filename

    try:
        upload.store(stream, path, create_parent_path_if_nonexistent=True)
    except FileExistsError:
        return Err(gettext('This logo file already exists.'))

    db_asset = _build_db_asset(
        kind.db_class, logo_asset_id, filename, asset_upload
    )
    db.session.add(db_asset)
    db.session.commit()

    return Ok(kind.to_url_path(party_id, filename))


def _build_db_asset(
    db_class: type,
    logo_asset_id: Any,
    filename: str,
    asset_upload: AssetImageUpload,
):
    asset_label = _determine_logo_label(
        asset_upload.label, asset_upload.original_filename, filename
    )
    if db_class is DbTournamentSponsorLogoAsset:
        return db_class(
            logo_asset_id,
            asset_upload.party_id,
            filename,
            asset_label,
            normalize_target_url(asset_upload.target_url),
            asset_upload.uploaded_by.id,
            datetime.utcnow(),
        )

    return db_class(
        logo_asset_id,
        asset_upload.party_id,
        filename,
        asset_label,
        asset_upload.uploaded_by.id,
        datetime.utcnow(),
    )


def _get_asset_choices(
    *,
    db_class,
    to_url_path,
    asset_directory_name: str,
) -> list[tuple[str, str]]:
    choices_by_url: dict[str, str] = {}

    db_assets = db.session.scalars(select(db_class)).all()
    for db_asset in db_assets:
        url_path = to_url_path(db_asset.party_id, db_asset.filename)
        choices_by_url[url_path] = db_asset.label

    for asset_party_id, path in _iter_asset_files_in_all_parties(
        asset_directory_name
    ):
        url_path = to_url_path(asset_party_id, path.name)
        choices_by_url.setdefault(url_path, _label_from_filename(path.stem))

    return sorted(choices_by_url.items(), key=lambda item: item[1].lower())


def _iter_asset_files(directory: Path) -> list[Path]:
    if not directory.exists() or not directory.is_dir():
        return []

    paths: list[Path] = []
    for path in sorted(directory.iterdir(), key=lambda item: item.name.lower()):
        if not path.is_file():
            continue
        if path.suffix.lower() not in ALLOWED_SUFFIXES:
            continue
        paths.append(path)

    return paths


def _iter_asset_files_in_all_parties(
    asset_directory_name: str,
) -> list[tuple[PartyID, Path]]:
    parties_directory = (
        get_current_byceps_app().byceps_config.data_path / 'parties'
    )
    if not parties_directory.exists() or not parties_directory.is_dir():
        return []

    asset_files: list[tuple[PartyID, Path]] = []
    for party_directory in sorted(
        parties_directory.iterdir(), key=lambda item: item.name.lower()
    ):
        if not party_directory.is_dir():
            continue

        asset_directory = party_directory / 'tournament' / asset_directory_name
        for path in _iter_asset_files(asset_directory):
            asset_files.append((PartyID(party_directory.name), path))

    return asset_files


def _unlink_file_if_exists(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        pass
