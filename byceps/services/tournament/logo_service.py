"""
byceps.services.tournament.logo_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import BinaryIO

from flask_babel import gettext

from byceps.byceps_app import get_current_byceps_app
from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util import upload
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .dbmodels import (
    DbTournamentTeamLogoAsset,
)
from .logo_common import (
    _determine_logo_label,
    ALLOWED_IMAGE_TYPES as ALLOWED_IMAGE_TYPES,
    MAXIMUM_DIMENSIONS,
)
from .logo_image_preparation import prepare_logo_image
from .logo_sponsor_assets import (
    delete_sponsor_logo_asset as delete_sponsor_logo_asset,
    find_sponsor_logo_asset as find_sponsor_logo_asset,
    get_sponsor_logo_assets as get_sponsor_logo_assets,
    get_sponsor_logo_choices as get_sponsor_logo_choices,
    is_known_sponsor_logo_url as is_known_sponsor_logo_url,
    set_sponsor_logo_label as set_sponsor_logo_label,
    upload_sponsor_logo_image as upload_sponsor_logo_image,
)
from .logo_tournament_assets import (
    delete_tournament_logo_asset as delete_tournament_logo_asset,
    find_tournament_logo_asset as find_tournament_logo_asset,
    get_tournament_logo_assets as get_tournament_logo_assets,
    get_tournament_logo_choices as get_tournament_logo_choices,
    is_known_tournament_logo_url as is_known_tournament_logo_url,
    set_tournament_logo_label as set_tournament_logo_label,
    upload_tournament_logo_image as upload_tournament_logo_image,
)
from .models import (
    LogoAssetID,
)


def upload_logo_image(
    party_id: PartyID,
    uploaded_by: User,
    stream: BinaryIO,
    *,
    label: str | None = None,
    original_filename: str | None = None,
) -> Result[str, str]:
    prepared = prepare_logo_image(
        stream, ALLOWED_IMAGE_TYPES, MAXIMUM_DIMENSIONS, force_square=True
    )
    if prepared.is_err():
        return Err(prepared.unwrap_err())
    image_type, stream = prepared.unwrap()

    logo_asset_id = LogoAssetID(generate_uuid7())
    filename = f'{logo_asset_id}.{image_type.name}'
    path = _get_logo_directory_path(party_id) / filename

    try:
        upload.store(stream, path, create_parent_path_if_nonexistent=True)
    except FileExistsError:
        return Err(gettext('This logo file already exists.'))

    db_logo_asset = DbTournamentTeamLogoAsset(
        logo_asset_id,
        party_id,
        filename,
        _determine_logo_label(label, original_filename, filename),
        uploaded_by.id,
        datetime.utcnow(),
    )
    db.session.add(db_logo_asset)
    db.session.commit()

    return Ok(_to_logo_url_path(party_id, filename))


def _get_logo_directory_path(party_id: PartyID) -> Path:
    return (
        get_current_byceps_app().byceps_config.data_path
        / 'parties'
        / party_id
        / 'tournament'
        / 'logos'
    )


def _to_logo_url_path(party_id: PartyID, filename: str) -> str:
    return f'/data/parties/{party_id}/tournament/logos/{filename}'
