"""
byceps.services.tournament.waitlist.waitlist_queries
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Read the waiting list and the state of the field it waits for.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament.checkin_service import (
    CheckinPhase,
    count_checkins,
    get_checkin_phase,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import (
    CheckinState,
    ParticipantID,
    Tournament,
    TournamentID,
)
from byceps.services.tournament.participant_state import (
    count_active_participants_for_tournament,
)
from byceps.services.tournament.tournament_queries import (
    ACTIVE_PARTICIPANT_STATUS_VALUES,
)

from .dbmodels import DbTournamentWaitlist, DbTournamentWaitlistEntry
from .models import FieldState, WaitingParticipant, WaitlistEntry


def is_enabled(tournament_id: TournamentID) -> bool:
    """Return whether the tournament has a waiting list."""
    return db.session.get(DbTournamentWaitlist, tournament_id) is not None


def is_release_notice_enabled(tournament_id: TournamentID) -> bool:
    """Return whether those still waiting at the draw are told that
    they have not got a place."""
    db_waitlist = db.session.get(DbTournamentWaitlist, tournament_id)
    return db_waitlist is not None and db_waitlist.notify_released


def get_waiting_participant_ids(
    tournament_ids: Iterable[TournamentID],
) -> set[ParticipantID]:
    tournament_id_list = list(tournament_ids)
    if not tournament_id_list:
        return set()

    return set(
        db.session.scalars(
            select(DbTournamentWaitlistEntry.participant_id).filter(
                DbTournamentWaitlistEntry.tournament_id.in_(tournament_id_list)
            )
        )
    )


def get_entries(tournament_id: TournamentID) -> list[WaitlistEntry]:
    """Return the active participants waiting, in the order of the list."""
    rows = db.session.execute(
        select(DbTournamentWaitlistEntry, DbTournamentParticipant)
        .join(
            DbTournamentParticipant,
            DbTournamentParticipant.id
            == DbTournamentWaitlistEntry.participant_id,
        )
        .filter(DbTournamentWaitlistEntry.tournament_id == tournament_id)
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
        .order_by(
            DbTournamentWaitlistEntry.created_at,
            DbTournamentWaitlistEntry.participant_id,
        )
    ).all()
    return [
        WaitlistEntry(
            participant_id=db_participant.id,
            name=db_participant.name,
            position=position,
            checked_in=db_participant.checkin_state
            == CheckinState.checked_in.value,
            created_at=db_entry.created_at,
        )
        for position, (db_entry, db_participant) in enumerate(rows, start=1)
    ]


def get_waiting(tournament_id: TournamentID) -> list[WaitingParticipant]:
    return [
        WaitingParticipant(
            participant_id=entry.participant_id, checked_in=entry.checked_in
        )
        for entry in get_entries(tournament_id)
    ]


def find_position(
    tournament_id: TournamentID, participant_id: ParticipantID
) -> int | None:
    """Return the place of the participant on the waiting list, if any."""
    for entry in get_entries(tournament_id):
        if entry.participant_id == participant_id:
            return entry.position

    return None


def get_field_state(tournament: Tournament) -> FieldState:
    checkins = count_checkins(tournament)
    return FieldState(
        participant_limit=tournament.participant_limit,
        participant_count=count_active_participants_for_tournament(
            tournament.party_id, tournament.id
        ),
        checked_in_count=checkins[0] if checkins is not None else 0,
        has_checkin=checkins is not None,
        checkin_closed=get_checkin_phase(tournament) == CheckinPhase.closed,
        drawn=is_field_drawn(tournament.id),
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
