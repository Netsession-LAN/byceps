"""
The timer and a change of the structure or the field at the same time:
the timer waits for the change instead of leaving the
tournament for its next run, so an overdue report times out in the
same run, as if the change had come first.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta
import threading

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament.confirmation_timeout import (
    resolve_pending_confirmations,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentMatch,
)
from byceps.services.tournament.models import MatchState, StageType

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
    _report_as_player,
)


WAIT_SECONDS = 10


def test_the_timer_waits_for_a_change_of_the_tournament(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament_id, match_id = _overdue_report(
        party, admin_user, make_user, make_ticket_category
    )
    locked, release = threading.Event(), threading.Event()
    holder = _start(admin_app, _hold_lock, tournament_id, locked, release)
    assert locked.wait(WAIT_SECONDS)
    counts: list[int] = []
    timer = _start(admin_app, _run_timer, counts)

    timer.join(1)  # the change is still running
    release.set()
    holder.join(WAIT_SECONDS)
    timer.join(WAIT_SECONDS)

    # Other tests may leave overdue reports behind; they count, too.
    assert len(counts) == 1
    assert counts[0] >= 1
    db.session.expire_all()
    db_match = db.session.get(DbTournamentMatch, match_id)
    assert db_match.state == MatchState.needs_admin_review.value


def _overdue_report(party, admin_user, make_user, make_ticket_category):
    tournament = _create_solo_duel(
        party.id, admin_user, 'timer-wait-', 'NS Timer Wait'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Final',
    )
    players = _make_users(make_user, 'NS_TimerWait_', 2)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    (match,) = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    _report_as_player(
        party.id,
        tournament.id,
        match.id,
        players[0],
        idempotency_key='first',
        winner_slot=1,
        score={'display': '1:0', 'slots': {'1': 1, '2': 0}},
        ranking={},
    ).unwrap()
    db_match = db.session.get(DbTournamentMatch, match.id)
    db_match.confirmation_deadline_at = datetime.utcnow() - timedelta(minutes=1)
    db.session.commit()
    return tournament.id, match.id


def _start(app, target, *args) -> threading.Thread:
    thread = threading.Thread(
        target=_in_app, args=(app, target, *args), daemon=True
    )
    thread.start()
    return thread


def _in_app(app, target, *args) -> None:
    with app.app_context():
        try:
            target(*args)
        finally:
            db.session.remove()


def _hold_lock(tournament_id, locked, release) -> None:
    """Lock the tournament like a change of its structure does."""
    db.session.scalar(
        select(DbTournament).filter_by(id=tournament_id).with_for_update()
    )
    locked.set()
    release.wait(WAIT_SECONDS)
    db.session.commit()


def _run_timer(counts: list[int]) -> None:
    counts.append(resolve_pending_confirmations())
