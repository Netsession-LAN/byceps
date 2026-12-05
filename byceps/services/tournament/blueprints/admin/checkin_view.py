"""
byceps.services.tournament.blueprints.admin.checkin_view
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The check-in of participants as the admin pages show it: whether an
admin may check a participant in now (and why not), and the state in
words that fit the window.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Any

from flask_babel import gettext

from byceps.services.tournament.checkin_rules import (
    get_checkin_refusal,
    get_drawn_checkin_windows,
)
from byceps.services.tournament.checkin_service import (
    CheckinPhase,
    get_checkin_phase,
)
from byceps.services.tournament.enum_labels import enum_label
from byceps.services.tournament.models import CheckinState


def get_admin_checkin_refusals(
    tournament: Any, participants: Iterable[Any]
) -> dict[Any, str | None]:
    """Return, by participant ID, why an admin must not check the
    participant in (or take the check-in back) now, or `None`
    (template global)."""
    drawn_windows = get_drawn_checkin_windows(tournament)
    now = datetime.utcnow()
    return {
        participant.id: get_checkin_refusal(
            tournament,
            participant,
            by_admin=True,
            now=now,
            drawn_windows=drawn_windows,
        )
        for participant in participants
    }


def get_admin_checkin_label(tournament: Any, participant: Any) -> str:
    """Return the participant's check-in state in words: one that has
    not checked in is "open" only while the window is (template
    global)."""
    state = participant.checkin_state
    if state != CheckinState.pending:
        return enum_label(state)

    phase = get_checkin_phase(tournament, participant_id=participant.id)
    if phase == CheckinPhase.before:
        return gettext('not open yet')
    if phase == CheckinPhase.closed:
        return gettext('not checked in')
    return enum_label(state)
