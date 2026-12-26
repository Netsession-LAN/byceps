"""
byceps.services.tournament.ticket_entries.reconciliation_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Reconcile the field of a tournament with the tickets of its categories:
by the timer (every tournament whose field can still change) and by an
admin (one tournament, after a preview).

A reconciliation locks the tournament exclusively, like a registration
or an admin who adds a player, and reads tickets and entries only
after that. So two reconciliations at the same time, or one and any
change of the field, run one after the other, and the second sees what
the first has done. The timer does not wait: it skips a tournament
that is locked and takes it in its next run.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
import structlog

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.ticketing.models.ticket import TicketID
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.models import (
    Tournament,
    TournamentID,
    TournamentStatus,
)
from byceps.services.tournament.service_helpers import db_tournament_to_model
from byceps.services.tournament.tournament_service import (
    find_tournament_for_party,
)
from byceps.services.tournament.tournament_situation import (
    check_action,
    lock_tournament_for,
    TournamentAction,
)
from byceps.services.user.models import User, UserID
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbTournamentTicketEntry, DbTournamentTicketSource
from .entry_changes import apply_reconciliation
from .reconciliation import reconcile
from .reconciliation_models import Reconciliation
from .reconciliation_state import (
    get_field_state,
    get_source_tickets,
    get_ticket_entries,
)
from .source_queries import get_sources, get_tournament_ids_to_reconcile


log = structlog.get_logger()


def preview_reconciliation(
    party_id: PartyID, tournament_id: TournamentID
) -> Result[Reconciliation, str]:
    """Return what a reconciliation would change now, without changing
    anything."""
    tournament = find_tournament_for_party(party_id, tournament_id)
    if tournament is None:
        return Err(gettext('Unknown tournament.'))

    return Ok(plan_reconciliation(tournament))


def plan_reconciliation(tournament: Tournament) -> Reconciliation:
    sources = get_sources(tournament.id)
    tickets = get_source_tickets(sources)
    entries = get_ticket_entries(tournament)
    field = get_field_state(tournament, sources, entries)
    return reconcile(tickets, entries, field)


def reconcile_tournament(
    party_id: PartyID, tournament_id: TournamentID, initiator: User
) -> Result[Reconciliation, str]:
    """Reconcile the tournament now; wait for a change of its field
    that is under way."""
    lock_result = lock_tournament_for(
        party_id, tournament_id, TournamentAction.manage_participants
    )
    if lock_result.is_err():
        db.session.rollback()
        return Err(lock_result.unwrap_err())

    tournament = db_tournament_to_model(lock_result.unwrap())
    return _reconcile_locked(tournament, initiator.id)


def reconcile_tournaments() -> int:
    """Reconcile every tournament whose field can still change, except
    those locked right now; return the number of changes."""
    change_count = 0
    for tournament_id in get_tournament_ids_to_reconcile():
        change_count += _reconcile_unless_locked(tournament_id)
    return change_count


def _reconcile_unless_locked(tournament_id: TournamentID) -> int:
    db_tournament = db.session.scalar(
        select(DbTournament)
        .filter_by(id=tournament_id)
        .with_for_update(skip_locked=True)
        .execution_options(populate_existing=True)
    )
    if (
        db_tournament is None
        or check_action(
            TournamentStatus(db_tournament.status),
            TournamentAction.manage_participants,
        ).is_err()
    ):
        db.session.rollback()
        return 0

    result = _reconcile_locked(db_tournament_to_model(db_tournament), None)
    if result.is_err():
        log.warning(
            'tournament.ticket_reconciliation_refused',
            tournament_id=str(tournament_id),
            reason=result.unwrap_err(),
        )
        return 0
    return result.unwrap().change_count


def _reconcile_locked(
    tournament: Tournament, initiator_id: UserID | None
) -> Result[Reconciliation, str]:
    """Apply and commit the changes.

    A ticket must not enter two users. A ticket that has entered a user
    elsewhere in the meantime (only possible if its category was the
    registration for two tournaments) makes the unique constraint refuse
    the changes; they are rolled back and refused.
    """
    reconciliation = plan_reconciliation(tournament)
    now = datetime.utcnow()
    try:
        apply_reconciliation(tournament, reconciliation, initiator_id, now)
        db.session.execute(
            update(DbTournamentTicketSource)
            .filter_by(tournament_id=tournament.id)
            .values(reconciled_at=now)
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        if not _is_any_ticket_entered(_get_new_ticket_ids(reconciliation)):
            raise
        return Err(
            gettext(
                'A ticket has entered its user elsewhere in the meantime. '
                'Please reconcile again.'
            )
        )

    return Ok(reconciliation)


def _get_new_ticket_ids(reconciliation: Reconciliation) -> set[TicketID]:
    return {addition.ticket_id for addition in reconciliation.additions} | {
        transfer.ticket_id for transfer in reconciliation.transfers
    }


def _is_any_ticket_entered(ticket_ids: set[TicketID]) -> bool:
    if not ticket_ids:
        return False
    return (
        db.session.scalar(
            select(
                select(DbTournamentTicketEntry.participant_id)
                .filter(DbTournamentTicketEntry.ticket_id.in_(ticket_ids))
                .exists()
            )
        )
        or False
    )
