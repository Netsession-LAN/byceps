"""
Tags of extensions next to the label of a match on the match page and
in the bracket – and nothing without an extension.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import match_tags
from byceps.services.tournament.models import StageType

from tests.helpers import generate_token, http_client
from tests.integration.services.tournament.service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
)


BASE_URL = 'http://www.acmecon.test/tournaments'
TAG = '<span class="tag tournament-match-tag">Tagged</span>'


@pytest.fixture(scope='module')
def live(site_app, party, admin_user, make_user, make_ticket_category):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-tags-', 'Tags Cup ' + generate_token()
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Bracket',
    )
    _register_with_tickets(
        party.id,
        tournament.id,
        _make_users(make_user, 'Tags_', 4),
        make_ticket_category,
    )
    _publish(party.id, tournament.id, admin_user)
    matches = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    return tournament, matches[0]


def _pages(site_app, live) -> list[str]:
    tournament, match = live
    pages = []
    with http_client(site_app) as client:
        for path in (f'/matches/{match.id}', '/bracket'):
            response = client.get(f'{BASE_URL}/{tournament.slug}{path}')
            assert response.status_code == 200
            pages.append(response.get_data(as_text=True))
    return pages


def test_tags_of_the_providers_are_shown(site_app, monkeypatch, live):
    monkeypatch.setattr(
        match_tags, '_tag_providers', [lambda match_ref: ['Tagged']]
    )

    for html in _pages(site_app, live):
        assert TAG in html


def test_without_provider_no_tag_is_shown(site_app, monkeypatch, live):
    monkeypatch.setattr(match_tags, '_tag_providers', [])

    for html in _pages(site_app, live):
        assert 'tournament-match-tag' not in html
