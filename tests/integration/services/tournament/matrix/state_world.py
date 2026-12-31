"""
The tournaments of the state tables (state × action): a solo and a team
tournament brought into one of the eleven situations of the target
tables, plus "not visible on the site" for the pages.

The cast and the building blocks are those of the permission matrix
(`permission_world.py`): solo participant `S` against `O`; teams `A`
(captain `C`, member `M`, substitute `E`), `X`, `F` and `Y`. Where a
situation cannot be reached through a service (times in the past), it
is written directly, as `permission_world.open_checkin_window` does.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime

from sqlalchemy import select, update

from byceps.database import db
from byceps.services.tournament import (
    checkin_service,
    match_queries,
    result_service,
    tournament_lifecycle_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import MatchState

from tests.helpers import generate_token

from .permission_world import (
    CHECKIN,
    DRAFT,
    HOUR,
    PLAYING,
    Cast,
    SiteWorld,
    build_site_world,
)


SITUATIONS = (
    'draft_reg_closed',
    'draft_reg_open',
    'draft_reg_deadline_passed',
    'draft_checkin_open',
    'live_before_checkin',
    'live_checkin_open',
    'live_checkin_closed_not_drawn',
    'live_playing',
    'live_all_matches_done',
    'canceled',
    'closed',
)
NOT_VISIBLE = 'not_visible_on_site'
DRAFT_SITUATIONS = frozenset(SITUATIONS[:4])
LIVE_SITUATIONS = frozenset(SITUATIONS[4:9])

# situation → phase of the permission world it starts from
_BASE_PHASE = {
    'draft_reg_closed': DRAFT,
    'draft_reg_open': DRAFT,
    'draft_reg_deadline_passed': DRAFT,
    'draft_checkin_open': DRAFT,
    'live_before_checkin': CHECKIN,
    'live_checkin_open': CHECKIN,
    'live_checkin_closed_not_drawn': CHECKIN,
    'live_playing': PLAYING,
    'live_all_matches_done': PLAYING,
    'canceled': PLAYING,
    'closed': PLAYING,
    NOT_VISIBLE: PLAYING,
}
OPEN_MATCH_STATES = frozenset(
    {
        MatchState.ready,
        MatchState.pending_confirmation,
        MatchState.needs_admin_review,
        MatchState.disputed,
    }
)
MAX_ROUNDS = 10


def build_situation(party, cast: Cast, situation: str) -> SiteWorld:
    """Both tournaments of a permission world, in the situation."""
    world = build_site_world(party, cast, _BASE_PHASE[situation])
    for tournament in (world.solo, world.team):
        _adjust(world, cast, tournament, situation)
    db.session.expire_all()
    return world


def _adjust(world: SiteWorld, cast: Cast, tournament, situation: str):
    adjust = _ADJUSTMENTS.get(situation)
    if adjust is not None:
        adjust(world, cast, tournament)


# --- times, written directly ----------------------------------------------------


def write_times(tournament, **offsets) -> None:
    """Set times of the tournament relative to now (in hours; `None`
    clears the time)."""
    now = datetime.utcnow()
    values = {
        name: (None if hours is None else now + hours * HOUR)
        for name, hours in offsets.items()
    }
    db.session.execute(
        update(DbTournament).filter_by(id=tournament.id).values(**values)
    )
    db.session.commit()


def check_in_by_admin(party_id, tournament, participant_id, admin) -> None:
    """Check a participant in as the admin would have while the window
    was open: an admin checks in only then (in a draft)
    or until the draw, so the window is opened for the call and set back
    afterwards. Where the situation has moved on (drawn, ended), the
    check-in is written directly, like other states no service reaches
    any more."""
    times = db.session.execute(
        select(
            DbTournament.checkin_open_at, DbTournament.checkin_close_at
        ).filter_by(id=tournament.id)
    ).one()
    write_times(tournament, checkin_open_at=-1, checkin_close_at=1)
    result = checkin_service.set_checkin_by_admin(
        party_id, tournament.id, participant_id, True, admin
    )
    write_fields(
        tournament, checkin_open_at=times[0], checkin_close_at=times[1]
    )
    if result.is_err():
        db.session.rollback()
        db.session.execute(
            update(DbTournamentParticipant)
            .filter_by(id=participant_id)
            .values(checkin_state='checked_in')
        )
        db.session.commit()


def write_fields(tournament, **values) -> None:
    db.session.execute(
        update(DbTournament).filter_by(id=tournament.id).values(**values)
    )
    db.session.commit()


ENDED = frozenset({'canceled', 'closed'})


@contextmanager
def as_draft(tournament, *, only=None) -> Iterator[None]:
    """Prepare a cell through a service that refuses the situation of
    the cell (a stage outside the draft, a prize or a removal after the
    end): the status is written to draft for the call and written back
    afterwards. With `only`, just in those statuses."""
    status = db.session.scalar(
        select(DbTournament.status).filter_by(id=tournament.id)
    )
    lift = status != 'draft' and (only is None or status in only)
    if lift:
        write_fields(tournament, status='draft')
    try:
        yield
    finally:
        if lift:
            write_fields(tournament, status=status)


def _registration_closed(world, cast, tournament) -> None:
    write_fields(tournament, registration_open=False)


def _deadline_passed(world, cast, tournament) -> None:
    write_times(tournament, registration_deadline=-1, roster_lock_at=-1)


def _draft_checkin_open(world, cast, tournament) -> None:
    # The target tables treat registration as still open here.
    write_times(
        tournament,
        registration_deadline=1,
        roster_lock_at=2,
        checkin_open_at=-1,
        checkin_close_at=1,
    )


def _before_checkin(world, cast, tournament) -> None:
    write_times(tournament, checkin_open_at=1, checkin_close_at=2)


def _checkin_closed(world, cast, tournament) -> None:
    write_times(tournament, checkin_open_at=-2, checkin_close_at=-1)


def _not_visible(world, cast, tournament) -> None:
    write_fields(tournament, visible_on_site=False)


# --- playing on -----------------------------------------------------------------


def complete_all_matches(party, tournament, admin) -> None:
    """Enter an admin result for every open match until none is left."""
    for _ in range(MAX_ROUNDS):
        open_matches = _open_matches(party, tournament)
        if not open_matches:
            return
        for match in open_matches:
            enter_admin_result(party, tournament, match, admin)
    raise AssertionError('matches still open after the last round')


def _open_matches(party, tournament) -> list:
    db.session.expire_all()
    matches = match_queries.get_matches_for_tournament(party.id, tournament.id)
    return [match for match in matches if match.state in OPEN_MATCH_STATES]


def enter_admin_result(party, tournament, match, admin, winner_slot=1):
    return result_service.report_result(
        party.id,
        tournament.id,
        match.id,
        result_service.ResultSubmission(
            actor_user_id=admin.id,
            idempotency_key='s-' + generate_token(),
            winner_slot=winner_slot,
            score={'display': '2:1', 'slots': {'1': 2, '2': 1}}
            if winner_slot == 1
            else {'display': '1:2', 'slots': {'1': 1, '2': 2}},
            actor_is_admin_or_referee=True,
            admin_comment='Decision of the tournament staff',
        ),
    ).unwrap()


def _all_matches_done(world, cast, tournament) -> None:
    complete_all_matches(world.party, tournament, cast.admin)


def _canceled(world, cast, tournament) -> None:
    tournament_lifecycle_service.cancel_tournament(
        world.party.id, tournament.id, cast.admin
    ).unwrap()


def _closed(world, cast, tournament) -> None:
    complete_all_matches(world.party, tournament, cast.admin)
    tournament_lifecycle_service.close_tournament(
        world.party.id, tournament.id, cast.admin
    ).unwrap()


_ADJUSTMENTS = {
    'draft_reg_closed': _registration_closed,
    'draft_reg_deadline_passed': _deadline_passed,
    'draft_checkin_open': _draft_checkin_open,
    'live_before_checkin': _before_checkin,
    'live_checkin_closed_not_drawn': _checkin_closed,
    'live_all_matches_done': _all_matches_done,
    'canceled': _canceled,
    'closed': _closed,
    NOT_VISIBLE: _not_visible,
}
