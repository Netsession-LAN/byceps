"""
Objects of a party and a tournament that admin routes address by ID:
category, rule template, prize, tournament logo, sponsor logo.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from io import BytesIO

from PIL import Image

from byceps.services.tournament import (
    logo_sponsor_assets,
    logo_tournament_assets,
    tournament_category_service,
    tournament_prize_service,
    tournament_rule_template_service,
)
from byceps.services.tournament.models import (
    LogoUpload,
    RuleTemplateBodyFormat,
)

from tests.helpers import generate_token


def party_objects(party, admin) -> dict:
    """IDs of a category, a rule template and two logos of the party."""
    token = generate_token(8).lower()
    category = tournament_category_service.create_tournament_category(
        party.id, 'Category ' + token
    ).unwrap()
    rule_template = (
        tournament_rule_template_service.create_tournament_rule_template(
            party.id,
            'rules-' + token,
            'Rules ' + token,
            RuleTemplateBodyFormat.markdown,
            'Play fair.',
        ).unwrap()
    )
    return {
        'category_id': category.id,
        'rule_template_id': rule_template.id,
        'tournament_logo_asset_id': _tournament_logo(party, admin, token),
        'sponsor_logo_asset_id': _sponsor_logo(party, admin, token),
    }


def prize_id(tournament):
    return (
        tournament_prize_service.create_tournament_prize(
            tournament.id, 1, RuleTemplateBodyFormat.markdown, 'A trophy'
        )
        .unwrap()
        .id
    )


def _png() -> BytesIO:
    buffer = BytesIO()
    Image.new('RGB', (8, 8)).save(buffer, 'PNG')
    buffer.seek(0)
    return buffer


def _tournament_logo(party, admin, token: str):
    label = 'Logo ' + token
    logo_tournament_assets.upload_tournament_logo_image(
        party.id, admin, _png(), label=label, original_filename='logo.png'
    ).unwrap()
    return _asset_id(logo_tournament_assets.get_tournament_logo_assets(), label)


def _sponsor_logo(party, admin, token: str):
    label = 'Sponsor ' + token
    logo_sponsor_assets.upload_sponsor_logo_image(
        party.id,
        admin,
        LogoUpload(stream=_png(), label=label, original_filename='logo.png'),
    ).unwrap()
    return _asset_id(logo_sponsor_assets.get_sponsor_logo_assets(), label)


def _asset_id(assets, label: str):
    return next(asset.id for asset in assets if asset.label == label)
