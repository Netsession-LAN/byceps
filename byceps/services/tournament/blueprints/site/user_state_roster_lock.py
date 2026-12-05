"""
byceps.services.tournament.blueprints.site.user_state_roster_lock
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What the roster lock takes away from the current user on the tournament
pages: founding or joining a team, and leaving a team as a plain member.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask import g

from byceps.services.tournament.models import RegistrationMode
from byceps.services.tournament.participant_state import (
    is_team_member_without_captaincy,
)
from byceps.services.tournament.roster_lock import is_roster_locked


def build_roster_lock_state(tournament, state: dict) -> dict:
    """Return the entries of the registration state the roster lock
    decides on."""
    is_locked = is_roster_locked(tournament, datetime.utcnow())
    is_team_registration_open = _is_team_registration_open(tournament, state)
    is_kept_in_team = is_locked and _is_plain_team_member(tournament, state)
    return {
        'can_register_team': is_team_registration_open and not is_locked,
        'can_unregister': state['can_unregister'] and not is_kept_in_team,
        'roster_lock_notice': is_kept_in_team
        or (is_locked and is_team_registration_open),
    }


def _is_team_registration_open(tournament, state: dict) -> bool:
    return (
        state['can_register']
        and tournament.registration_mode != RegistrationMode.solo
    )


def _is_plain_team_member(tournament, state: dict) -> bool:
    return state['can_unregister'] and is_team_member_without_captaincy(
        tournament.id, g.user.id
    )
