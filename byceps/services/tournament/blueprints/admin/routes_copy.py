"""
byceps.services.tournament.blueprints.admin.routes_copy
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Copy a tournament of the party, offered on the page to create a
tournament (see `tournament_copy_service`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from uuid import UUID

from flask import g, request
from flask_babel import gettext

from byceps.services.tournament import tournament_service
from byceps.services.tournament.tournament_copy_service import copy_tournament
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.views import permission_required, redirect_to

from .result_helpers import get_party_or_404
from .tournament_creation import build_unique_slug, is_slug_taken


def get_copyable_tournaments(party_id) -> list:
    """The tournaments of the party, by title."""
    return sorted(
        tournament_service.get_tournaments_for_party(party_id),
        key=lambda tournament: tournament.title.casefold(),
    )


def _parse_source_id() -> UUID | None:
    try:
        return UUID((request.form.get('source_tournament_id') or '').strip())
    except ValueError:
        return None


def _copy(party_id, source_id):
    source = tournament_service.find_tournament_for_party(party_id, source_id)
    if source is None:
        return None, gettext('Unknown tournament.')

    title = gettext('%(title)s (copy)', title=source.title)
    slug = build_unique_slug(
        title, lambda value: is_slug_taken(party_id, value)
    )
    if slug is None:
        return None, gettext(
            'The title needs letters or digits for the address.'
        )

    result = copy_tournament(
        party_id, source.id, g.user.as_user(), title=title, slug=slug
    )
    if result.is_err():
        return None, result.unwrap_err()
    return result.unwrap(), None


def register(blueprint):
    @blueprint.post('/for_party/<party_id>/copy')
    @permission_required('tournament.manage')
    def copy(party_id):
        party = get_party_or_404(party_id)
        source_id = _parse_source_id()
        if source_id is None:
            flash_error(gettext('Please choose a tournament to copy.'))
            return redirect_to('.create_form', party_id=party.id)

        tournament, error = _copy(party.id, source_id)
        if tournament is None:
            flash_error(error)
            return redirect_to('.create_form', party_id=party.id)

        flash_success(
            gettext(
                'Tournament "%(title)s" has been created as a copy.',
                title=tournament.title,
            )
        )
        return redirect_to(
            '.view', party_id=party.id, tournament_id=tournament.id
        )
