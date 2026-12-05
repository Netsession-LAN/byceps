"""
Which matches need the tournament admins.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

import pytest

from byceps.services.tournament.match_attention import (
    does_match_need_admins,
    is_confirmation_overdue,
    select_matches_needing_admins,
)
from byceps.services.tournament.models import MatchState


NOW = datetime(2026, 12, 23, 12, 0)
PAST = NOW - timedelta(minutes=1)
FUTURE = NOW + timedelta(minutes=1)


@dataclass
class _Match:
    state: MatchState
    confirmation_deadline_at: datetime | None = None


@pytest.mark.parametrize(
    ('match', 'expected'),
    [
        (_Match(MatchState.needs_admin_review), True),
        (_Match(MatchState.disputed), True),
        (_Match(MatchState.pending_confirmation, PAST), True),
        (_Match(MatchState.pending_confirmation, NOW), True),
        (_Match(MatchState.pending_confirmation, FUTURE), False),
        (_Match(MatchState.pending_confirmation), False),
        (_Match(MatchState.ready, PAST), False),
        (_Match(MatchState.completed), False),
    ],
)
def test_does_match_need_admins(match, expected):
    assert does_match_need_admins(match, NOW) is expected


def test_only_a_waiting_confirmation_is_overdue():
    assert is_confirmation_overdue(
        _Match(MatchState.pending_confirmation, PAST), NOW
    )
    assert not is_confirmation_overdue(
        _Match(MatchState.needs_admin_review, PAST), NOW
    )


def test_the_order_of_the_matches_is_kept():
    first = _Match(MatchState.disputed)
    second = _Match(MatchState.pending_confirmation, PAST)
    matches = [first, _Match(MatchState.ready), second]

    assert select_matches_needing_admins(matches, NOW) == [first, second]
