"""
Extensions add to the pages of the tournament blueprints.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.blueprints import extension_points


@pytest.fixture
def clean_extension_points(monkeypatch):
    for name in [
        '_tournament_view_tabs',
        '_tournament_view_context_providers',
        '_site_index_context_providers',
    ]:
        value = getattr(extension_points, name)
        monkeypatch.setattr(extension_points, name, type(value)())


def test_tournament_view_context_of_all_providers_is_merged(
    clean_extension_points,
):
    extension_points.add_tournament_view_context_provider(
        lambda party_id, tournament, context: {'a': party_id}
    )
    extension_points.add_tournament_view_context_provider(
        lambda party_id, tournament, context: {'b': context['x']}
    )

    assert extension_points.collect_tournament_view_context(
        'party', None, {'x': 2}
    ) == {'a': 'party', 'b': 2}


def test_without_providers_there_is_no_additional_context(
    clean_extension_points,
):
    assert extension_points.collect_tournament_view_context('p', None, {}) == {}
    assert extension_points.collect_site_index_context('p', set()) == {}


def test_site_index_context_providers_get_the_tournament_ids(
    clean_extension_points,
):
    extension_points.add_site_index_context_provider(
        lambda party_id, tournament_ids: {'count': len(tournament_ids)}
    )

    assert extension_points.collect_site_index_context('p', {1, 2}) == {
        'count': 2
    }


def test_tournament_view_tabs_are_added(clean_extension_points):
    extension_points.add_tournament_view_tab('extra')

    assert extension_points.get_tournament_view_tabs() == {'extra'}
