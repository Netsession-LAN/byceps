"""
byceps.services.tournament.late_registration.late_registration_queries
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Whether a tournament takes late registrations, and whether its field
has been drawn.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament.checkin_service import (
    CheckinPhase,
    get_checkin_phase,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
)
from byceps.services.tournament.field_membership import (
    is_field_managed_by_extension,
)
from byceps.services.tournament.models import (
    Tournament,
    TournamentID,
    TournamentStatus,
)

from .dbmodels import DbTournamentLateRegistration


def is_enabled(tournament_id: TournamentID) -> bool:
    """Return whether late registration is switched on for the
    tournament."""
    return (
        db.session.get(DbTournamentLateRegistration, tournament_id) is not None
    )


def is_in_effect(tournament_id: TournamentID) -> bool:
    """Return whether late registration is switched on for the
    tournament and no extension decides who takes part in it."""
    return is_enabled(tournament_id) and not is_field_managed_by_extension(
        tournament_id
    )


def is_field_drawn(tournament_id: TournamentID) -> bool:
    """Return whether participants have been drawn into a match of the
    tournament."""
    return (
        db.session.scalar(
            select(
                select(DbTournamentMatchSlot.id)
                .join(
                    DbTournamentMatch,
                    DbTournamentMatch.id == DbTournamentMatchSlot.match_id,
                )
                .filter(DbTournamentMatch.tournament_id == tournament_id)
                .filter(DbTournamentMatchSlot.participant_id.is_not(None))
                .exists()
            )
        )
        or False
    )


def is_open(tournament: Tournament) -> bool:
    """Return whether the tournament has started and still takes late
    registrations."""
    return (
        tournament.status == TournamentStatus.live
        and is_in_effect(tournament.id)
        and not is_field_drawn(tournament.id)
    )


def has_checkin_ended(tournament: Tournament, now: datetime) -> bool:
    """Return whether the check-in of the tournament has ended."""
    return get_checkin_phase(tournament, now) == CheckinPhase.closed
