"""
byceps.services.tournament.ticket_entries.source_queries
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Read which ticket categories are the registration for which tournament.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import select

from byceps.database import db
from byceps.services.ticketing.models.ticket import TicketCategoryID
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.models import TournamentID, TournamentStatus

from .dbmodels import DbTournamentTicketSource
from .models import TicketSource


def to_source(db_source: DbTournamentTicketSource) -> TicketSource:
    return TicketSource(
        id=db_source.id,
        tournament_id=db_source.tournament_id,
        ticket_category_id=db_source.ticket_category_id,
        division_id=db_source.division_id,
        created_at=db_source.created_at,
        reconciled_at=db_source.reconciled_at,
    )


def get_sources(tournament_id: TournamentID) -> list[TicketSource]:
    db_sources = db.session.scalars(
        select(DbTournamentTicketSource)
        .filter_by(tournament_id=tournament_id)
        .order_by(DbTournamentTicketSource.created_at)
    ).all()
    return [to_source(db_source) for db_source in db_sources]


def has_sources(tournament_id: TournamentID) -> bool:
    return (
        db.session.scalar(
            select(
                select(DbTournamentTicketSource.id)
                .filter_by(tournament_id=tournament_id)
                .exists()
            )
        )
        or False
    )


def is_category_assigned(ticket_category_id: TicketCategoryID) -> bool:
    return (
        db.session.scalar(
            select(
                select(DbTournamentTicketSource.id)
                .filter_by(ticket_category_id=ticket_category_id)
                .exists()
            )
        )
        or False
    )


def get_assigned_category_ids() -> set[TicketCategoryID]:
    return set(
        db.session.scalars(
            select(DbTournamentTicketSource.ticket_category_id)
        ).all()
    )


def get_tournament_ids_to_reconcile() -> list[TournamentID]:
    """Return the tournaments with ticket categories whose field can
    still change."""
    return list(
        db.session.scalars(
            select(DbTournamentTicketSource.tournament_id)
            .join(
                DbTournament,
                DbTournament.id == DbTournamentTicketSource.tournament_id,
            )
            .filter(
                DbTournament.status.in_(
                    [TournamentStatus.draft.value, TournamentStatus.live.value]
                )
            )
            .distinct()
        ).all()
    )
