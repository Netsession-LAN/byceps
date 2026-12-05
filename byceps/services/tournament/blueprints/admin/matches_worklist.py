"""
byceps.services.tournament.blueprints.admin.matches_worklist
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The matches tab as a work list: each match in the situation an admin
looks for (needs you, ready, waits for the confirmation, waits for its
participants, completed), and the participants' reports an admin can
take over right in the list.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from byceps.services.tournament.match_attention import does_match_need_admins
from byceps.services.tournament.models import MatchState
from byceps.services.tournament.result_takeover import get_open_reports
from byceps.services.user import user_service


# The situations, in the order the filter offers them.
MATCH_SITUATIONS = ('needs_you', 'ready', 'confirming', 'waiting', 'completed')

_SITUATION_BY_STATE = {
    MatchState.ready: 'ready',
    MatchState.pending_confirmation: 'confirming',
    MatchState.pending: 'waiting',
    MatchState.completed: 'completed',
}

# Reports can be taken over while a match waits for a decision.
_REPORT_STATES = frozenset(
    {
        MatchState.pending_confirmation,
        MatchState.needs_admin_review,
        MatchState.disputed,
    }
)


def collect_matches_worklist(context: dict[str, Any]) -> dict[str, Any]:
    """Return the situation of each match, the number of matches per
    situation and the reports to take over."""
    now = datetime.utcnow()
    matches = context['sorted_matches']
    situation_by_match_id = {
        match.id: _get_situation(match, now) for match in matches
    }
    counts = dict.fromkeys(MATCH_SITUATIONS, 0)
    for situation in situation_by_match_id.values():
        counts[situation] += 1

    return {
        'match_situation_by_id': situation_by_match_id,
        'match_situation_counts': counts,
        **_collect_open_reports(matches),
    }


def _get_situation(match: Any, now: datetime) -> str:
    if does_match_need_admins(match, now):
        return 'needs_you'
    return _SITUATION_BY_STATE.get(match.state, 'needs_you')


def _collect_open_reports(matches: list[Any]) -> dict[str, Any]:
    reports_by_match_id = {
        match.id: reports
        for match in matches
        if match.state in _REPORT_STATES
        and (reports := get_open_reports(match.id))
    }
    user_ids = {
        report.actor_user_id
        for reports in reports_by_match_id.values()
        for report in reports
    }
    return {
        'open_reports_by_match_id': reports_by_match_id,
        'report_users_by_id': user_service.get_users_indexed_by_id(user_ids),
    }
