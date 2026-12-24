"""
byceps.services.tournament.ticket_entries.hooks
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What participants from tickets change in the tournament core, through
its extension points. For a tournament without an assigned ticket
category, every hook leaves the decision to the core.

- Users do not register and unregister themselves: their ticket is
    their registration.
- While the tournament runs, its field can still change until it has
    been drawn (for a tournament with divisions, these decide).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
)
from byceps.services.tournament.models import (
    ParticipantID,
    Tournament,
    TournamentID,
    TournamentStatus,
)

from .source_queries import has_sources


def refuse_self_registration(tournament: Tournament) -> str | None:
    if not has_sources(tournament.id):
        return None
    return gettext('Your ticket is your registration.')


def decide_field_change(
    tournament: Tournament, _participant_id: ParticipantID | None
) -> bool | None:
    """While the tournament runs, its field may change until it has
    been drawn."""
    if tournament.status != TournamentStatus.live or not has_sources(
        tournament.id
    ):
        return None

    return not is_field_drawn(tournament.id)


def is_field_drawn(tournament_id: TournamentID) -> bool:
    """Return whether participants have been drawn into a match of the
    tournament."""
    return _exists_drawn_slot(DbTournamentMatch.tournament_id == tournament_id)


def is_participant_drawn(participant_id: ParticipantID) -> bool:
    """Return whether the participant has been drawn into a match."""
    return _exists_drawn_slot(
        DbTournamentMatchSlot.participant_id == participant_id
    )


def _exists_drawn_slot(condition) -> bool:
    return (
        db.session.scalar(
            select(
                select(DbTournamentMatchSlot.id)
                .join(
                    DbTournamentMatch,
                    DbTournamentMatch.id == DbTournamentMatchSlot.match_id,
                )
                .filter(condition)
                .filter(DbTournamentMatchSlot.participant_id.is_not(None))
                .exists()
            )
        )
        or False
    )
