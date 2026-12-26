"""
Extensions add to the pages of the tournament blueprints.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.blueprints import extension_points
from byceps.util.result import Err, Ok


@pytest.fixture
def clean_extension_points(monkeypatch):
    for name in [
        '_tournament_view_tabs',
        '_tournament_view_context_providers',
        '_site_index_context_providers',
        '_stage_form_settings_parsers',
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


@pytest.fixture
def no_slot_templates(monkeypatch):
    monkeypatch.setattr(extension_points, '_slot_templates', {})


@pytest.mark.parametrize('slot', sorted(extension_points.TEMPLATE_SLOTS))
def test_slots_are_empty_without_extensions(no_slot_templates, slot):
    assert extension_points.get_slot_templates(slot) == []


def test_slot_templates_keep_the_order_they_were_added(no_slot_templates):
    slot = 'admin.tournament.stages'
    extension_points.add_slot_template(slot, 'a.html')
    extension_points.add_slot_template(slot, 'b.html')

    assert extension_points.get_slot_templates(slot) == ['a.html', 'b.html']
    assert extension_points.get_slot_templates('admin.tournament.tabs') == []


def test_unknown_slot_is_refused(no_slot_templates):
    with pytest.raises(ValueError):
        extension_points.add_slot_template('admin.unknown', 'a.html')


def test_site_tournament_context_of_all_providers_is_merged(monkeypatch):
    monkeypatch.setattr(
        extension_points, '_site_tournament_context_providers', []
    )
    assert extension_points.collect_site_tournament_context('p', None) == {}

    extension_points.add_site_tournament_context_provider(
        lambda party_id, tournament: {'a': party_id}
    )

    assert extension_points.collect_site_tournament_context('p', None) == {
        'a': 'p'
    }


def test_stage_form_settings_pass_through_the_parsers(clean_extension_points):
    assert extension_points.parse_stage_form_settings({}, {'a': 1}) == Ok(
        {'a': 1}
    )

    extension_points.add_stage_form_settings_parser(
        lambda form_data, settings: Ok(settings | {'b': form_data['b']})
    )

    assert extension_points.parse_stage_form_settings({'b': 2}, {'a': 1}) == Ok(
        {'a': 1, 'b': 2}
    )


def test_first_error_of_a_stage_form_parser_is_returned(
    clean_extension_points,
):
    extension_points.add_stage_form_settings_parser(
        lambda form_data, settings: Err('wrong')
    )
    extension_points.add_stage_form_settings_parser(
        lambda form_data, settings: Ok({})
    )

    assert extension_points.parse_stage_form_settings({}, {}) == Err('wrong')
