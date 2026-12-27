"""
byceps.services.tournament.waitlist.hooks
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What the waiting list changes in the tournament core, through its
extension points and signals. For a tournament without a waiting list,
every hook leaves the decision to the core.

-   Those waiting do not belong to the field.
-   Once the tournament is full, a registration goes on the waiting list
    instead of being refused – until the field is drawn.
-   When a participant leaves the field before the draw, the check-in
    ends, or the field is about to be drawn, those waiting move up.
-   When the field has been drawn, whoever is still waiting leaves the
    list and gets the coins back.

All of this runs in the transaction of the action, under the exclusive
lock of the tournament that the action holds.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentParticipant,
)
from byceps.services.tournament.field_membership import (
    is_field_managed_by_extension,
)
from byceps.services.tournament.models import (
    ParticipantID,
    Tournament,
    TournamentID,
)
from byceps.services.tournament.service_helpers import db_tournament_to_model

from . import waitlist_queries
from .models import WaitlistEvent
from .waitlist_changes import (
    move_waitlist,
    refund_waiting_participant,
    remove_entry,
)
from .waitlist_service import add_entry


# field filter


def get_participant_ids_outside_field(
    tournament_ids: set[TournamentID],
) -> set[ParticipantID]:
    return waitlist_queries.get_waiting_participant_ids(tournament_ids)


# registrations beyond the limit


def accepts_registration_overflow(tournament: Tournament) -> bool:
    return (
        waitlist_queries.is_enabled(tournament.id)
        and not is_field_managed_by_extension(tournament.id)
        and not waitlist_queries.is_field_drawn(tournament.id)
    )


def take_registration_overflow(
    tournament: Tournament, participant_id: ParticipantID
) -> None:
    add_entry(tournament, participant_id)


# closing the field


def close_field(tournament: Tournament) -> None:
    if waitlist_queries.is_enabled(tournament.id):
        move_waitlist(tournament, WaitlistEvent.field_closing)


# signals


def on_participant_left(
    _sender: Any, *, tournament_id: TournamentID, **kwargs: Any
) -> None:
    """A participant has been removed or disqualified: if it was waiting,
    it leaves the list with its coins; else its place is free."""
    tournament = _find_tournament_with_waitlist(tournament_id)
    if tournament is None:
        return

    participant_id = kwargs.get('participant_id') or kwargs['db_participant'].id
    if remove_entry(participant_id):
        db_participant = db.session.get(DbTournamentParticipant, participant_id)
        refund_waiting_participant(
            tournament, db_participant, kwargs.get('initiator_id')
        )
        return

    move_waitlist(tournament, WaitlistEvent.place_freed)


def on_tournament_published(
    _sender: Any, *, db_tournament: DbTournament, **kwargs: Any
) -> None:
    """Teams that are not ready have left at the start: fill their
    places."""
    if waitlist_queries.is_enabled(db_tournament.id):
        move_waitlist(
            db_tournament_to_model(db_tournament),
            WaitlistEvent.place_freed,
            kwargs.get('initiator_id'),
        )


def on_stage_generated(
    _sender: Any, *, tournament_id: TournamentID, **_kwargs: Any
) -> None:
    tournament = _find_tournament_with_waitlist(tournament_id)
    if tournament is not None:
        move_waitlist(tournament, WaitlistEvent.drawn)


def _find_tournament_with_waitlist(
    tournament_id: TournamentID,
) -> Tournament | None:
    if not waitlist_queries.is_enabled(tournament_id):
        return None

    db_tournament = db.session.get(DbTournament, tournament_id)
    return db_tournament_to_model(db_tournament) if db_tournament else None
