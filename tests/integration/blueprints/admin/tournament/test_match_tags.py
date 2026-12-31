"""
Tags of extensions next to the label of a match: on the match page, in
the bracket of the stage and in the list of matches – and nothing
without an extension.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import match_tags


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']


TAG = '<span class="tag tournament-match-tag">'


@pytest.fixture(scope='module')
def live(page_make_tourney):
    return page_make_tourney(count=4)


@pytest.fixture
def tagged(monkeypatch):
    monkeypatch.setattr(
        match_tags,
        '_tag_providers',
        [
            lambda match_ref: [f'Round {match_ref.round_no}'],
            lambda match_ref: ['Tagged'],
        ],
    )


@pytest.fixture
def untagged(monkeypatch):
    monkeypatch.setattr(match_tags, '_tag_providers', [])


def _pages(client, live) -> dict[str, str]:
    match = live.open_matches()[0]
    urls = {
        'match': f'{live.url}/matches/{match.id}',
        'bracket': f'{live.url}?tab=seeding&stage_id={live.stage.id}',
        'matches': f'{live.url}?tab=matches',
    }
    pages = {}
    for name, url in urls.items():
        response = client.get(url)
        assert response.status_code == 200
        pages[name] = response.get_data(as_text=True)
    return pages


def test_tags_of_the_providers_are_shown(tagged, page_client, live):
    pages = _pages(page_client, live)

    assert ' · Round 1 · Tagged' in pages['match']
    for name in ('bracket', 'matches'):
        assert f'{TAG}Round 1</span> {TAG}Tagged</span>' in pages[name], name


def test_without_provider_no_tag_is_shown(untagged, page_client, live):
    pages = _pages(page_client, live)

    for html in pages.values():
        assert 'tournament-match-tag' not in html
        assert 'Tagged' not in html
