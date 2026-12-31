"""
byceps.services.tournament.blueprints.admin.tournament_creation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Presets of the page to create a tournament and the field values it
creates the tournament with (see `routes_create`).

A new tournament is a draft that is neither visible on the website nor
open for registration. Everything not asked for on the page gets the
preset of the creation form.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from flask_babel import to_utc

from byceps.services.party.models import Party, PartyID
from byceps.services.tournament import tournament_service
from byceps.services.tournament.models import (
    CoinChargeMode,
    RegistrationMode,
    TournamentMode,
)
from byceps.services.tournament.tournament_category_service import (
    get_tournament_categories_for_party,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from .structure_templates import get_preselected_key
from .tournament_form_helpers import slugify_tournament_title


_MAX_SLUG_LENGTH = 60
_MAX_SLUG_SUFFIX = 99


def get_create_form_data(party: Party) -> dict[str, Any]:
    """Return the presets: the category of the newest tournament of the
    party (else the first one), the start of the party, and the default
    stage template."""
    return {
        'category_id': _get_preset_category_id(party.id),
        'starts_at': party.starts_at,
        'structure_template': get_preselected_key(None),
    }


def _get_preset_category_id(party_id: PartyID) -> str | None:
    tournaments = tournament_service.get_tournaments_for_party(party_id)
    if tournaments:
        # Tournament IDs are UUIDv7 and sort by creation time.
        newest = max(tournaments, key=lambda tournament: tournament.id)
        return str(newest.category_id)

    categories = get_tournament_categories_for_party(party_id)
    return str(categories[0].id) if categories else None


def build_unique_slug(
    title: str, is_taken: Callable[[str], bool]
) -> str | None:
    """Return a slug from the title that is not taken yet, with a
    counter attached if necessary; `None` if the title has no letters
    or digits to build one from."""
    base = slugify_tournament_title(title)
    if not base:
        return None

    if not is_taken(base):
        return base

    for number in range(2, _MAX_SLUG_SUFFIX + 1):
        suffix = f'-{number}'
        candidate = base[: _MAX_SLUG_LENGTH - len(suffix)].rstrip('-') + suffix
        if not is_taken(candidate):
            return candidate

    return None


def is_slug_taken(party_id: PartyID, slug: str) -> bool:
    return (
        tournament_service.find_tournament_by_slug_for_party(party_id, slug)
        is not None
    )


def build_created_field_values(
    form: Any, mode: TournamentMode
) -> TournamentFieldValues:
    """Return the field values of the new tournament; the mode is the
    one of the chosen stage template."""
    registration_mode = RegistrationMode(form.registration_mode.data)
    starts_at = form.starts_at.data
    return TournamentFieldValues(
        title=form.title.data.strip(),
        mode=mode,
        registration_mode=registration_mode,
        game=form.game.data,
        starts_at=to_utc(starts_at) if starts_at else None,
        visible_on_site=False,
        registration_open=False,
        team_size=(
            form.team_size.data
            if registration_mode == RegistrationMode.team
            else 1
        ),
        substitute_count=0,
        participant_limit=form.participant_limit.data,
        coin_charge_mode=CoinChargeMode.all_members,
    )
