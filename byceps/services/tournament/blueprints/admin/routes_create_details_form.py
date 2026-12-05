"""
byceps.services.tournament.blueprints.admin.routes_create_details_form
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Checks of the details step of the tournament creation wizard and the
wizard state it stores (see `routes_create_details`).

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from flask_babel import gettext

from byceps.services.party.models import PartyID
from byceps.services.tournament.blueprints.admin.routes_tournament_form_checks import (
    get_sponsor_logo_error,
    is_invalid_tournament_logo_url,
    stripped_or_none,
)
from byceps.services.tournament.blueprints.admin.wizard_helpers import (
    slugify_tournament_title,
)
from byceps.services.tournament.blueprints.extension_points import (
    get_wizard_details_extensions,
)
from byceps.util.framework.flash import flash_error
from byceps.util.result import Err, Ok


@dataclass(frozen=True, kw_only=True)
class DetailsSelection:
    tournament_logo_url: str | None
    is_sponsored: bool
    sponsor_logo_url: str | None
    extension_state: dict[str, Any]


def _get_logo_error(
    party_id: PartyID,
    tournament_logo_url: str | None,
    is_sponsored: bool,
    sponsor_logo_url: str | None,
) -> str | None:
    if is_invalid_tournament_logo_url(party_id, tournament_logo_url):
        return gettext('Invalid tournament logo selected.')
    return get_sponsor_logo_error(party_id, is_sponsored, sponsor_logo_url)


def parse_details_selection(
    party_id: PartyID, form: Any
) -> DetailsSelection | None:
    """Check logos and the fields of extensions; flash the error and
    return `None`."""
    tournament_logo_url = stripped_or_none(form.tournament_logo_url.data)
    is_sponsored = bool(form.is_sponsored.data)
    sponsor_logo_url = stripped_or_none(form.sponsor_logo_url.data)
    error = _get_logo_error(
        party_id, tournament_logo_url, is_sponsored, sponsor_logo_url
    )
    if error is not None:
        flash_error(error)
        return None

    extension_state: dict[str, Any] = {}
    for extension in get_wizard_details_extensions():
        match extension.parse_form(party_id, form):
            case Ok(values):
                extension_state.update(values)
            case Err(message):
                flash_error(message)
                return None

    return DetailsSelection(
        tournament_logo_url=tournament_logo_url,
        is_sponsored=is_sponsored,
        sponsor_logo_url=sponsor_logo_url,
        extension_state=extension_state,
    )


def build_details_state(
    form: Any, selection: DetailsSelection
) -> dict[str, Any]:
    """Return the wizard state of the details step."""
    slug = form.slug.data.strip()
    if not slug:
        slug = slugify_tournament_title(form.title.data)

    return {
        'slug': slug,
        'title': form.title.data.strip(),
        'subtitle': stripped_or_none(form.subtitle.data),
        'logo_url': selection.tournament_logo_url,
        'is_sponsored': selection.is_sponsored,
        'sponsor_logo_url': selection.sponsor_logo_url
        if selection.is_sponsored
        else None,
        'game': stripped_or_none(form.game.data),
        'rules_page_slug': stripped_or_none(form.rules_template_slug.data),
        **selection.extension_state,
    }
