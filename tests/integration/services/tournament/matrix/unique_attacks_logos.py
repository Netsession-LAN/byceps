"""
The attacks on the uniqueness rules of the three logo tables (proof
N12): two uploads at the same time that draw the same asset ID, which
is also the file name. A fresh UUID makes that practically impossible;
the rule has to hold even then.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from io import BytesIO

from PIL import Image
from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament import (
    logo_service,
    logo_sponsor_assets,
    logo_tournament_assets,
)
from byceps.services.tournament.dbmodels.logo import (
    DbTournamentLogoAsset,
    DbTournamentSponsorLogoAsset,
    DbTournamentTeamLogoAsset,
)
from byceps.services.tournament.models import LogoUpload
from byceps.util.uuid import generate_uuid7

from .unique_attacks import Attack, SameFirstDraw, twice


def _png() -> BytesIO:
    buffer = BytesIO()
    Image.new('RGB', (8, 8)).save(buffer, 'PNG')
    buffer.seek(0)
    return buffer


def _logo(module, upload, db_class):
    def attack(env, monkeypatch) -> Attack:
        asset_id = generate_uuid7()
        monkeypatch.setattr(
            module, 'generate_uuid7', SameFirstDraw(asset_id, generate_uuid7)
        )
        party_id = env.parties[0].id
        return Attack(
            actions=twice(lambda: upload(env, party_id)),
            count=lambda: _count_logo(db_class, party_id, asset_id),
        )

    return attack


def _count_logo(db_class, party_id, asset_id) -> int:
    db.session.expire_all()
    return db.session.scalar(
        select(func.count())
        .select_from(db_class)
        .filter_by(party_id=party_id)
        .filter(db_class.filename.like(f'{asset_id}.%'))
    )


def _upload_tournament_logo(env, party_id):
    return logo_tournament_assets.upload_tournament_logo_image(
        party_id, env.cast.admin, _png(), label='Same'
    )


def _upload_sponsor_logo(env, party_id):
    return logo_sponsor_assets.upload_sponsor_logo_image(
        party_id,
        env.cast.admin,
        LogoUpload(stream=_png(), label='Same', original_filename='same.png'),
    )


def _upload_team_logo(env, party_id):
    return logo_service.upload_logo_image(
        party_id, env.cast.admin, _png(), label='Same'
    )


LOGO_ATTACKS: dict[str, Callable[..., Attack]] = {
    'tournament_logo_assets: unique(party_id, filename)': _logo(
        logo_tournament_assets, _upload_tournament_logo, DbTournamentLogoAsset
    ),
    'tournament_sponsor_logo_assets: unique(party_id, filename)': _logo(
        logo_sponsor_assets, _upload_sponsor_logo, DbTournamentSponsorLogoAsset
    ),
    'tournament_team_logo_assets: unique(party_id, filename)': _logo(
        logo_service, _upload_team_logo, DbTournamentTeamLogoAsset
    ),
}
