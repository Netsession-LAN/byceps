"""
A stored result counts once its match is completed.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from types import SimpleNamespace as NS

import pytest

from byceps.services.tournament.models import MatchState
from byceps.services.tournament.result_counting import (
    does_result_count,
    select_counting_results,
)


@pytest.mark.parametrize(
    ('state', 'expected'),
    [
        (MatchState.pending, False),
        (MatchState.ready, False),
        (MatchState.pending_confirmation, False),
        (MatchState.needs_admin_review, False),
        (MatchState.disputed, False),
        (MatchState.completed, True),
    ],
)
def test_only_a_completed_match_counts(state, expected):
    assert does_result_count(NS(state=state)) is expected


def test_waiting_results_are_left_out():
    matches = [
        NS(id='done', state=MatchState.completed),
        NS(id='waiting', state=MatchState.pending_confirmation),
        NS(id='open', state=MatchState.ready),
    ]
    results = {'done': 'r1', 'waiting': 'r2'}

    assert select_counting_results(matches, results) == {'done': 'r1'}
