"""
byceps.services.tournament.match_attention
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Matches that need the tournament admins.

A match needs the admins when it is in review or disputed, and when the
deadline for the confirmation of its result has passed. Such a match
goes to review when the timer runs; until then, it is overdue.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Any

from .models import MatchState


_ADMIN_DECIDES_STATES = frozenset(
    {MatchState.needs_admin_review, MatchState.disputed}
)


def is_confirmation_overdue(match, now: datetime | None = None) -> bool:
    """Return `True` if the deadline for the confirmation of the match's
    result has passed, but the match has not gone to review yet."""
    if match.state != MatchState.pending_confirmation:
        return False

    deadline = match.confirmation_deadline_at
    if deadline is None:
        return False

    return deadline <= (now or datetime.utcnow())


def does_match_need_admins(match, now: datetime) -> bool:
    """Return `True` if the admins have to decide the match."""
    return match.state in _ADMIN_DECIDES_STATES or is_confirmation_overdue(
        match, now
    )


def select_matches_needing_admins(
    matches: Iterable[Any], now: datetime
) -> list[Any]:
    """Return the matches the admins have to decide, in their order."""
    return [match for match in matches if does_match_need_admins(match, now)]
