"""
Reconciliations at the same time as each other, as the timer and as an
admin who adds a player: every ticket enters its user once, and nobody
gets a server error. The two unique constraints of the participants
from tickets are attacked, too.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from contextlib import contextmanager
from datetime import datetime

from sqlalchemy import delete, func, select, text

from byceps.database import db
from byceps.services.tournament import participant_admin_service
from byceps.services.tournament.ticket_entries import (
    reconciliation_service,
    source_service,
)
from byceps.services.tournament.ticket_entries.dbmodels import (
    DbTournamentTicketEntry,
    DbTournamentTicketSource,
)
from byceps.util.uuid import generate_uuid7

from .race_helpers import count_ok, errors, run_at_once, run_between
from .ticket_entry_helpers import (
    active_user_ids,
    assign_category,
    create_category,
    create_tournament,
    issue_ticket,
    make_players,
)


def _set_up(party, admin_user, make_user, make_ticket_category, count=3):
    tournament = create_tournament(party, admin_user)
    category = create_category(party, make_ticket_category)
    players = make_players(make_user, count)
    tickets = [issue_ticket(category, player) for player in players]
    assign_category(party, tournament, category, admin_user)
    return tournament, category, players, tickets


def _entry_count(ticket_ids) -> int:
    db.session.expire_all()
    return db.session.scalar(
        select(func.count())
        .select_from(DbTournamentTicketEntry)
        .filter(DbTournamentTicketEntry.ticket_id.in_(ticket_ids))
    )


def _reconcile(party, tournament, admin_user):
    return lambda: reconciliation_service.reconcile_tournament(
        party.id, tournament.id, admin_user
    )


def test_two_reconciliations_enter_each_user_once(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament, _, players, tickets = _set_up(
        party, admin_user, make_user, make_ticket_category
    )

    outcomes = run_at_once(
        admin_app,
        [
            _reconcile(party, tournament, admin_user),
            _reconcile(party, tournament, admin_user),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    changes = sorted(o.value.unwrap().change_count for o in outcomes)
    assert changes == [0, 3]
    assert active_user_ids(tournament) == sorted(
        (p.id for p in players), key=str
    )
    assert _entry_count([t.id for t in tickets]) == 3


def test_button_and_timer_enter_each_user_once(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament, _, players, tickets = _set_up(
        party, admin_user, make_user, make_ticket_category
    )

    outcomes = run_at_once(
        admin_app,
        [
            _reconcile(party, tournament, admin_user),
            reconciliation_service.reconcile_tournaments,
        ],
    )

    assert errors(outcomes) == []
    assert len(active_user_ids(tournament)) == len(players)
    assert _entry_count([t.id for t in tickets]) == 3


def test_the_timer_skips_a_tournament_being_reconciled(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    """The timer does not wait for a reconciliation under way: it is
    done before it, and leaves the tournament to it."""
    tournament, _, players, tickets = _set_up(
        party, admin_user, make_user, make_ticket_category
    )
    done = []

    def by_button():
        result = _reconcile(party, tournament, admin_user)()
        done.append('button')
        return result

    def by_timer():
        result = reconciliation_service.reconcile_tournaments()
        done.append('timer')
        return result

    outer, inner = run_between(admin_app, by_button, by_timer)

    assert errors([outer, inner]) == []
    assert done == ['timer', 'button']
    assert outer.value.unwrap().change_count == 3
    assert len(active_user_ids(tournament)) == len(players)
    assert _entry_count([t.id for t in tickets]) == 3


def test_reconciliation_and_admin_addition_enter_a_user_once(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament, _, players, _ = _set_up(
        party, admin_user, make_user, make_ticket_category, count=1
    )
    [player] = players

    outcomes = run_at_once(
        admin_app,
        [
            _reconcile(party, tournament, admin_user),
            lambda: participant_admin_service.add_user_participant_by_admin(
                party.id, tournament.id, player, admin_user
            ),
        ],
    )

    assert errors(outcomes) == []
    assert active_user_ids(tournament) == [player.id]


# unique constraints


def test_a_category_is_assigned_once_at_the_same_time(
    admin_app, party, admin_user, make_ticket_category
):
    first = create_tournament(party, admin_user)
    second = create_tournament(party, admin_user)
    category = create_category(party, make_ticket_category)

    outcomes = run_at_once(
        admin_app,
        [
            _assign(party, tournament, category, admin_user)
            for tournament in (first, second)
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    assert _source_count(category.id) == 1


def _assign(party, tournament, category, admin_user):
    return lambda: source_service.create_source(
        party.id, tournament.id, category.id, None, admin_user
    )


def _source_count(category_id) -> int:
    db.session.expire_all()
    return db.session.scalar(
        select(func.count())
        .select_from(DbTournamentTicketSource)
        .filter_by(ticket_category_id=category_id)
    )


def test_a_ticket_enters_its_user_once_across_tournaments(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    """Bypass the rule "one tournament per category" (as data from
    before it might) and reconcile both tournaments at once: the unique
    ticket refuses the second one cleanly."""
    first, category, _, tickets = _set_up(
        party, admin_user, make_user, make_ticket_category, count=2
    )
    second = create_tournament(party, admin_user)

    with _category_assigned_twice(second, category):
        outcomes = run_at_once(
            admin_app,
            [
                _reconcile(party, tournament, admin_user)
                for tournament in (first, second)
            ],
        )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    assert _entry_count([t.id for t in tickets]) == 2


@contextmanager
def _category_assigned_twice(tournament, category):
    """Assign the category to a second tournament, past the unique
    constraint; restore it afterwards."""
    name = _drop_unique_constraint()
    db.session.add(
        DbTournamentTicketSource(
            generate_uuid7(),
            tournament.id,
            category.id,
            None,
            datetime.utcnow(),
        )
    )
    db.session.commit()
    try:
        yield
    finally:
        db.session.rollback()
        db.session.execute(
            delete(DbTournamentTicketSource).filter_by(
                tournament_id=tournament.id
            )
        )
        db.session.execute(
            text(
                f'ALTER TABLE {_SOURCES} ADD CONSTRAINT {name} '
                'UNIQUE (ticket_category_id)'
            )
        )
        db.session.commit()


_SOURCES = DbTournamentTicketSource.__tablename__


def _drop_unique_constraint() -> str:
    name = db.session.scalar(
        text(
            'SELECT conname FROM pg_constraint '
            "WHERE conrelid = CAST(:table AS regclass) AND contype = 'u'"
        ),
        {'table': _SOURCES},
    )
    db.session.execute(text(f'ALTER TABLE {_SOURCES} DROP CONSTRAINT {name}'))
    return name
