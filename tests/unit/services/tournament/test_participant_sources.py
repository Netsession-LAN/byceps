"""
The participants of a stage come from a registered source.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from types import SimpleNamespace as NS

import pytest

from byceps.services.tournament import (
    generation_participants,  # noqa: F401  # registers the core sources
    participant_sources,
)
from byceps.util.result import Ok


def test_core_sources_are_registered():
    assert participant_sources.get_participant_source_modes() == {
        'builder_fixed_participants',
        'stage_match_qualifiers',
        'stage_qualifiers',
    }


@pytest.mark.parametrize(
    ('mode', 'keeps_order'),
    [
        ('builder_fixed_participants', True),
        ('stage_match_qualifiers', True),
        ('stage_qualifiers', True),
        (None, False),
        ('tournament', False),
    ],
)
def test_core_sources_keep_their_order(mode, keeps_order):
    assert (
        participant_sources.does_participant_source_keep_order(mode)
        == keeps_order
    )


@pytest.mark.parametrize('mode', [None, '', 'tournament', 'unknown'])
def test_without_registered_source_the_whole_field_plays(mode):
    assert participant_sources.find_participant_selector(mode) is None


def test_extension_can_add_a_source(monkeypatch):
    monkeypatch.setattr(participant_sources, '_selectors', {})

    def selector(request):
        return Ok(request.eligible_participants[:1])

    participant_sources.register_participant_source(
        'extra', selector, keeps_order=False
    )

    assert participant_sources.find_participant_selector('extra') is selector
    assert not participant_sources.does_participant_source_keep_order('extra')


def test_source_cannot_be_registered_twice(monkeypatch):
    monkeypatch.setattr(participant_sources, '_selectors', {})
    participant_sources.register_participant_source(
        'extra', lambda r: Ok([]), keeps_order=True
    )

    with pytest.raises(ValueError):
        participant_sources.register_participant_source(
            'extra', lambda r: Ok([]), keeps_order=True
        )


def _stage(mode=None):
    return NS(settings={'participant_source_mode': mode} if mode else {})


def test_without_resolver_the_mode_names_the_selector(monkeypatch):
    monkeypatch.setattr(participant_sources, '_stage_selector_resolvers', [])

    assert participant_sources.find_participant_selector_for_stage(
        _stage('stage_qualifiers')
    ) is participant_sources.find_participant_selector('stage_qualifiers')
    assert (
        participant_sources.find_participant_selector_for_stage(_stage())
        is None
    )


def test_resolver_chooses_the_selector_whatever_the_mode(monkeypatch):
    monkeypatch.setattr(participant_sources, '_stage_selector_resolvers', [])

    def selector(request):
        return Ok([])

    chosen = _stage()
    participant_sources.register_stage_selector_resolver(
        lambda stage: selector if stage is chosen else None
    )

    assert (
        participant_sources.find_participant_selector_for_stage(chosen)
        is selector
    )
    assert participant_sources.find_participant_selector_for_stage(
        _stage('stage_qualifiers')
    ) is participant_sources.find_participant_selector('stage_qualifiers')
