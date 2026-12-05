"""
"My matches" lists open matches by stage first, then by time: a main
stage may be scheduled before its preliminary ends.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime
from types import SimpleNamespace

from byceps.services.tournament.blueprints.site.user_state_overview_rows import (
    _current_user_overview_match_sort_key,
)
from byceps.services.tournament.models import MatchState


def _row(stage_order_no, hour, state=MatchState.ready):
    match = SimpleNamespace(
        state=state,
        scheduled_at=datetime(2026, 12, 23, hour),
        round_no=1,
        match_no=1,
    )
    return {'match': match, 'stage_order_no': stage_order_no}


def test_matches_are_sorted_by_stage_then_time():
    main_early = _row(2, 10)
    preliminary_late = _row(1, 12)
    done = _row(1, 9, MatchState.completed)

    rows = sorted(
        [done, main_early, preliminary_late],
        key=_current_user_overview_match_sort_key,
    )

    assert rows == [preliminary_late, main_early, done]
