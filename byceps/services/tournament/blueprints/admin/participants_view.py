"""
byceps.services.tournament.blueprints.admin.participants_view
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The participants tab: whether admins may add a participant or team now,
and why not.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask_babel import gettext

from byceps.services.tournament.field_changes import may_change_field


def get_admin_addition_refusal(
    tournament: Any, active_participant_count: int
) -> str | None:
    """Return why admins cannot add a participant or team now, or
    `None` (the same reasons the addition itself gives)."""
    if not may_change_field(tournament):
        return gettext('Participants can only be managed in draft.')

    limit = tournament.participant_limit
    if limit is not None and active_participant_count >= limit:
        return gettext('The tournament is full.')

    return None
