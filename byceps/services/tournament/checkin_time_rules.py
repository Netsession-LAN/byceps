"""
byceps.services.tournament.checkin_time_rules
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The check-in window of a tournament must fit: it starts before it ends,
and it ends at the start of the tournament at the latest.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext


def get_checkin_times_error(
    open_at: datetime | None,
    close_at: datetime | None,
    starts_at: datetime | None,
) -> str | None:
    """Return an error message, or `None` if the times fit (as far as
    they are set)."""
    if _is_reversed(open_at, close_at):
        return gettext('The check-in must end after it starts.')

    last = close_at if close_at is not None else open_at
    if _is_reversed(last, starts_at, allow_equal=True):
        return gettext(
            'The check-in must not end after the start of the tournament.'
        )

    return None


def _is_reversed(
    earlier: datetime | None,
    later: datetime | None,
    *,
    allow_equal: bool = False,
) -> bool:
    """Return whether both are set and `later` is not after `earlier`
    (with `allow_equal`: is before it)."""
    if earlier is None or later is None:
        return False
    if allow_equal:
        return later < earlier
    return later <= earlier
