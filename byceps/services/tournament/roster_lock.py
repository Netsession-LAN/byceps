"""
byceps.services.tournament.roster_lock
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

From the roster lock on, players can no longer change team rosters:
nobody can found or join a team, captains can no longer add, remove or
promote members or change the invite code, and members can no longer
leave their team. A captain can still withdraw the whole team. Admins
are not bound by the roster lock.

Without a roster lock time, rosters stay open until the tournament goes
live.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext

from .models import ParticipantStatus, Tournament


def is_roster_locked(tournament: Tournament, now: datetime) -> bool:
    """Return `True` if the tournament's roster lock time has been reached."""
    roster_lock_at = tournament.roster_lock_at
    return roster_lock_at is not None and now >= roster_lock_at


def get_roster_lock_error(tournament: Tournament) -> str | None:
    """Return an error message if team rosters are locked right now."""
    if not is_roster_locked(tournament, datetime.utcnow()):
        return None

    return gettext('The team rosters are locked. Please contact an admin.')


def get_participant_locked_error(db_participant) -> str | None:
    """Return an error message if an admin has locked the participant:
    then the players change nothing any more (members, captain, invite
    code, ready, withdrawing); the admins still can."""
    if db_participant.status != ParticipantStatus.locked.value:
        return None

    return gettext(
        'This participant has been locked by an admin. Please contact an admin.'
    )
