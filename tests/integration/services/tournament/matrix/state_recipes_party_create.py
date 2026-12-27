"""
Creating a tournament in the state table "party × action": the one
creation page (title, game, category, start, participants, places,
format, optionally the slug) and what it stores, and the copy of a
tournament of the party offered on the same page.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable

from byceps.services.tournament import (
    tournament_queries,
    tournament_service,
)
from byceps.services.tournament.models import TournamentStatus

from .state_recipes_party import (
    PartyAction,
    PartyContext,
    _post,
    _tournament,
)


CREATE = '/for_party/<party_id>/create'
COPY = '/for_party/<party_id>/copy'
NOTHING_CHOSEN = 'no tournament chosen'
TAKEN_SLUG = 'slug already taken'
TITLE_MISSING = 'title missing'
SLUG_FROM_TITLE = 'no slug, title of another tournament'
TEMPLATE = 'single_elimination'


def create_data(category_id, token: str) -> dict:
    return {
        'title': 'Create ' + token,
        'game': 'Game',
        'category_id': str(category_id),
        'starts_at': '2026-12-01T18:00',
        'registration_mode': 'solo',
        'team_size': '2',
        'participant_limit': '8',
        'structure_template': TEMPLATE,
        'slug': 'create-' + token,
    }


def _create(context: PartyContext, variant: str) -> PartyAction:
    data = create_data(context.objects['category_id'], context.token)
    ids: set = set()
    if variant == TAKEN_SLUG:
        taken = _tournament(context)
        data['slug'] = taken.slug
        ids = {taken.id}
    elif variant == TITLE_MISSING:
        data['title'] = ''
    elif variant == SLUG_FROM_TITLE:
        taken = _tournament(context)
        data['slug'] = ''
        data['title'] = taken.slug
        ids = {taken.id}
    return PartyAction(
        call=_post(CREATE, data, party_id=context.party.id),
        effect=_created_effect(context, data),
        tournament_ids=ids,
    )


def _created_effect(context: PartyContext, data: dict) -> Callable:
    slug = data['slug'] or data['title'] + '-2'
    return lambda response, changed: _is_new_draft(context.party, slug)


def _is_new_draft(party, slug: str) -> bool:
    """A hidden draft with the registration closed and the structure of
    the template."""
    tournament = tournament_service.find_tournament_by_slug_for_party(
        party.id, slug
    )
    if tournament is None:
        return False
    stages = tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    )
    return (
        tournament.status == TournamentStatus.draft
        and not tournament.visible_on_site
        and not tournament.registration_open
        and [stage.type.value for stage in stages] == [TEMPLATE]
    )


def _copy(context: PartyContext, variant: str) -> PartyAction:
    source = _tournament(context)
    chosen = '' if variant == NOTHING_CHOSEN else str(source.id)
    return PartyAction(
        call=_post(
            COPY, {'source_tournament_id': chosen}, party_id=context.party.id
        ),
        effect=lambda response, changed: _is_copy(context.party, source),
        tournament_ids={source.id},
    )


def _is_copy(party, source) -> bool:
    """Another tournament, a hidden draft with the title of the
    original and a suffix."""
    return any(
        tournament.id != source.id
        and tournament.title.startswith(source.title + ' (')
        and tournament.status == TournamentStatus.draft
        and not tournament.visible_on_site
        for tournament in tournament_service.get_tournaments_for_party(party.id)
    )


CREATE_RECIPES = {
    'create': _create,
    'copy': _copy,
}
