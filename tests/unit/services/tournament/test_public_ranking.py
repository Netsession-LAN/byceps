"""
The tab "Final standings and prizes" links the ranking page on the
website of the tournament's party.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from types import SimpleNamespace as NS

import pytest

from byceps.services.tournament.blueprints.admin import public_ranking


PARTY = NS(id='party-1', brand_id='brand-1')
TOURNAMENT = NS(slug='cup')


def _site(server_name, party_id='party-1', *, enabled=True, archived=False):
    return NS(
        server_name=server_name,
        party_id=party_id,
        enabled=enabled,
        archived=archived,
    )


@pytest.mark.parametrize(
    ('sites', 'expected'),
    [
        (
            [_site('www.example.test')],
            'https://www.example.test/tournaments/cup/ranking',
        ),
        (
            [
                _site('old.example.test', 'party-0'),
                _site('off.example.test', enabled=False),
                _site('archive.example.test', archived=True),
                _site('www.example.test'),
            ],
            'https://www.example.test/tournaments/cup/ranking',
        ),
        ([_site('old.example.test', 'party-0')], None),
        ([], None),
    ],
)
def test_find_public_ranking_url(monkeypatch, sites, expected):
    monkeypatch.setattr(
        public_ranking.site_service,
        'get_sites_for_brand',
        lambda brand_id: sites if brand_id == 'brand-1' else [],
    )

    assert public_ranking.find_public_ranking_url(PARTY, TOURNAMENT) == expected
