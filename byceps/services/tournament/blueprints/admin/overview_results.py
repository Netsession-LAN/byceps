"""
byceps.services.tournament.blueprints.admin.overview_results
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The results on the overview of a tournament: the matches that need the
admins apart from the results that count.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from byceps.services.tournament.match_attention import (
    is_confirmation_overdue,
    select_matches_needing_admins,
)
from byceps.services.tournament.result_counting import select_counting_results


def collect_overview_results(context: dict[str, Any]) -> dict[str, Any]:
    """Return the matches that need the admins and the results that
    count, from the matches and results of the view context."""
    now = datetime.utcnow()
    matches = context['sorted_matches']
    attention_matches = select_matches_needing_admins(matches, now)
    return {
        'attention_matches': attention_matches,
        'overdue_match_count': sum(
            1
            for match in attention_matches
            if is_confirmation_overdue(match, now)
        ),
        'counting_results_by_match_id': select_counting_results(
            matches, context['results_by_match_id']
        ),
    }
