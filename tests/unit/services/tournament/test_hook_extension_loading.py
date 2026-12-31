"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)

The services load the extensions before they ask their hooks, so that
these are in place in a process that sets up no blueprint.
"""

from types import SimpleNamespace as NS

import pytest

from byceps.services.tournament import (
    checkin_windows,
    field_changes,
    participant_sources,
    stage_start_times,
)
from byceps.services.tournament.models import TournamentStatus


TOURNAMENT = NS(
    status=TournamentStatus.draft,
    starts_at=None,
    checkin_open_at=None,
    checkin_close_at=None,
)
STAGE = NS(settings={})


def _ask_checkin_window():
    checkin_windows.get_checkin_window(TOURNAMENT)


def _ask_field_change():
    field_changes.may_change_field(TOURNAMENT)


def _ask_stage_selector():
    participant_sources.find_participant_selector_for_stage(STAGE)


def _ask_stage_start():
    stage_start_times.get_stage_starts_at(TOURNAMENT, STAGE)


@pytest.mark.parametrize(
    ('module', 'hooks_name', 'ask'),
    [
        (checkin_windows, '_resolvers', _ask_checkin_window),
        (field_changes, '_policies', _ask_field_change),
        (participant_sources, '_stage_selector_resolvers', _ask_stage_selector),
        (stage_start_times, '_resolvers', _ask_stage_start),
    ],
)
def test_extensions_are_loaded_before_the_hooks_are_asked(
    monkeypatch, module, hooks_name, ask
):
    calls = []
    monkeypatch.setattr(module, hooks_name, [])
    monkeypatch.setattr(module, 'load_extensions', lambda: calls.append(1))

    ask()

    assert calls == [1]
