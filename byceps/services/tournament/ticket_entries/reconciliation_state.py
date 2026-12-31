"""
byceps.services.tournament.ticket_entries.reconciliation_state
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Read what a reconciliation needs: the valid tickets of the assigned
categories, the entries from tickets, and the state of the field.

The tickets are only read; the ticketing is not changed.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import select

from byceps.database import db
from byceps.services.ticketing.dbmodels.ticket import DbTicket
from byceps.services.tournament.dbmodels import DbTournamentParticipant
from byceps.services.tournament.divisions.division_queries import (
    count_members,
    find_division,
    get_division_ids_by_participant,
    has_divisions,
    is_division_drawn,
)
from byceps.services.tournament.divisions.models import DivisionID
from byceps.services.tournament.field_changes import may_change_field
from byceps.services.tournament.models import Tournament
from byceps.services.tournament.participant_state import (
    count_active_participants_for_tournament,
)
from byceps.services.tournament.tournament_queries import (
    ACTIVE_PARTICIPANT_STATUS_VALUES,
)

from .dbmodels import DbTournamentTicketEntry
from .hooks import is_field_drawn, is_participant_drawn
from .models import TicketSource
from .reconciliation_models import FieldState, SourceTicket, TicketEntry


def get_source_tickets(sources: list[TicketSource]) -> list[SourceTicket]:
    """Return the tickets of the categories that have not been
    revoked."""
    division_ids = {
        source.ticket_category_id: source.division_id for source in sources
    }
    if not division_ids:
        return []

    rows = db.session.execute(
        select(
            DbTicket.id,
            DbTicket.created_at,
            DbTicket.used_by_id,
            DbTicket.category_id,
        )
        .filter(DbTicket.category_id.in_(division_ids.keys()))
        .filter(DbTicket.revoked == False)  # noqa: E712
    ).all()
    return [
        SourceTicket(
            id=row.id,
            created_at=row.created_at,
            user_id=row.used_by_id,
            division_id=division_ids[row.category_id],
        )
        for row in rows
    ]


def get_ticket_entries(tournament: Tournament) -> list[TicketEntry]:
    rows = db.session.execute(
        select(
            DbTournamentTicketEntry.participant_id,
            DbTournamentTicketEntry.ticket_id,
            DbTournamentParticipant.user_id,
            DbTournamentParticipant.status,
        )
        .join(
            DbTournamentParticipant,
            DbTournamentParticipant.id
            == DbTournamentTicketEntry.participant_id,
        )
        .filter(DbTournamentParticipant.tournament_id == tournament.id)
    ).all()
    division_ids = get_division_ids_by_participant(tournament.id)
    return [_to_entry(tournament, row, division_ids) for row in rows]


def _to_entry(tournament: Tournament, row, division_ids: dict) -> TicketEntry:
    is_active = row.status in ACTIVE_PARTICIPANT_STATUS_VALUES
    return TicketEntry(
        participant_id=row.participant_id,
        ticket_id=row.ticket_id,
        user_id=row.user_id,
        division_id=division_ids.get(row.participant_id),
        is_active=is_active,
        is_drawn=is_active and _is_drawn(tournament, row.participant_id),
    )


def _is_drawn(tournament: Tournament, participant_id) -> bool:
    """Return whether the participant must stay in the field: drawn, or
    the field may not change (any more)."""
    return not may_change_field(
        tournament, participant_id
    ) or is_participant_drawn(participant_id)


def get_field_state(
    tournament: Tournament,
    sources: list[TicketSource],
    entries: list[TicketEntry],
) -> FieldState:
    targets = {source.division_id for source in sources}
    return FieldState(
        open_targets=frozenset(
            target for target in targets if _is_open(tournament, target)
        ),
        free_places=_get_free_places(tournament, targets),
        other_user_ids=frozenset(
            _get_active_user_ids(tournament)
            - {entry.user_id for entry in entries if entry.is_active}
        ),
    )


def _is_open(tournament: Tournament, target: DivisionID | None) -> bool:
    """Return whether users can be entered into the division (or the
    whole field) now."""
    if not may_change_field(tournament):
        return False
    if target is None:
        # With divisions, they decide (see their hooks).
        return has_divisions(tournament.id) or not is_field_drawn(tournament.id)
    division = find_division(tournament.id, target)
    return division is not None and not is_division_drawn(division)


def _get_free_places(
    tournament: Tournament, targets: set[DivisionID | None]
) -> dict[DivisionID | None, int]:
    free_places: dict[DivisionID | None, int] = {}
    if tournament.participant_limit is not None:
        active_count = count_active_participants_for_tournament(
            tournament.party_id, tournament.id
        )
        free_places[None] = max(tournament.participant_limit - active_count, 0)

    for target in targets - {None}:
        division = find_division(tournament.id, target)
        if division is not None and division.participant_limit is not None:
            free_places[target] = max(
                division.participant_limit - count_members(division.id), 0
            )
    return free_places


def _get_active_user_ids(tournament: Tournament) -> set:
    return set(
        db.session.scalars(
            select(DbTournamentParticipant.user_id)
            .filter_by(tournament_id=tournament.id)
            .filter(
                DbTournamentParticipant.status.in_(
                    ACTIVE_PARTICIPANT_STATUS_VALUES
                )
            )
            .filter(DbTournamentParticipant.user_id.is_not(None))
        ).all()
    )
