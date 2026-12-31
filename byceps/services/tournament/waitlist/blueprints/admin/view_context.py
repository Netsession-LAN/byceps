"""
byceps.services.tournament.waitlist.blueprints.admin.view_context
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What the detail page of a tournament shows of the waiting list.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from byceps.services.tournament.field_membership import (
    is_field_managed_by_extension,
)
from byceps.services.tournament.waitlist import waitlist_queries
from byceps.services.tournament.waitlist.signals import waitlist_released


def collect_view_context(
    _party_id: Any, tournament: Any, _context: dict[str, Any]
) -> dict[str, Any]:
    enabled = waitlist_queries.is_enabled(tournament.id)
    return {
        'waitlist_enabled': enabled,
        'waitlist_entries': (
            waitlist_queries.get_entries(tournament.id) if enabled else []
        ),
        'waitlist_offered': enabled
        or not is_field_managed_by_extension(tournament.id),
        'waitlist_notify_released': enabled
        and waitlist_queries.is_release_notice_enabled(tournament.id),
        # Only offered if a part (e.g. the notifications) listens.
        'waitlist_release_notice_offered': bool(waitlist_released.receivers),
    }
