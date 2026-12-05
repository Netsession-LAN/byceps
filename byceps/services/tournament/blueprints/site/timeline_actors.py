"""
byceps.services.tournament.blueprints.site.timeline_actors
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Who made an entry of the match history, as shown publicly: the names
of the tournament admins are not shown.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations


# Actions only the tournament admins take; who it was is not shown.
_ADMIN_TIMELINE_ACTIONS = frozenset(
    {
        'match_disputed',
        'match_rescheduled',
        'result_deleted',
        'flatout2_match_host_updated_by_admin',
    }
)


def is_admin_timeline_entry(entry) -> bool:
    """Tell whether the tournament admins made the entry: publicly,
    their names are not shown."""
    if entry['action'] in _ADMIN_TIMELINE_ACTIONS:
        return True
    return entry['action'] == 'result_reported' and bool(
        entry.get('payload', {}).get('reason_code')
    )
