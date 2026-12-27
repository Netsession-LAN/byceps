"""
Crossing, subspace T1: what a case has to end with, written down from the
user guide, and the end state read from the database.

-   Registering needs a ticket of one's own and a free place; the site
    refuses it once the deadline has passed (the deadline itself has not
    passed yet). Admins add under the same rules, also after the deadline
    (`playing.rst` "Registering", `organizing.rst` "Participants").
-   A team is complete with *team size* members and can grow to *team
    size + substitutes*; one more is refused. Every member needs a
    ticket. From the roster lock on (the moment itself included) nobody
    joins on the site; admins may add members while the tournament is a
    draft (`organizing.rst` "Roster lock"). The deadline is about new
    registrations only, so joining before the lock is possible after it.
-   The captain marks a team as ready once it has the required number of
    members; admins can set the status to ready.
-   Coins: the registering player or captain pays; members pay as well if
    every member pays. Nobody deregisters; refunds come only at the
    start: a team that is not ready when the tournament goes live is
    withdrawn and refunded like a deregistration, and with the rule
    "until the first own match" a participant who missed the check-in is
    refunded at the drawing.
-   Going live needs two participants that are ready, and every ready
    team must have a valid size (`organizing.rst` "Status of a
    tournament").
-   Check-in: players and captains of ready participants check in during
    the window; admins while the tournament is live. Only participants
    who checked in are drawn, everybody else is marked as missed; without
    a check-in every ready participant is drawn (`organizing.rst`
    "Check-In").

What the guide leaves open is not checked: the drawing when fewer than
two participants are left after the check-in.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentCoinLedgerEntry,
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
    DbTournamentTeamMember,
)
from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
)

from .cases import CHECKIN_OFF, CHECKIN_SOME_MISSED
from .crossing_t1 import AFTER, BEFORE, COINS_OFF
from .crossing_t1_driver import T1Run, entrants
from .driver_setup import COIN_COST


GO_LIVE = 'go live'
CHECK_IN = 'check in'


OK, REFUSED = 'ok', 'refused'
OPEN = 'not checked (the guide leaves it open)'
_START_STEPS = frozenset({GO_LIVE, CHECK_IN, 'draw'})


# --- registration ------------------------------------------------------------


def expected_registration(run: T1Run) -> dict[str, object]:
    case = run.case
    admin = case['way'] == 'admin'
    members = case['size'] + case['substitutes'] if run.is_team else 1
    tickets = [True] * members
    if not case['ticket']:
        tickets[-1] = False
    registered = _registered(case, admin, tickets[0])
    steps: dict[str, object] = {'register': OK if registered else REFUSED}
    if registered:
        steps.update(_expected_joins(run, admin, tickets))
    return steps


def _registered(case, admin: bool, has_ticket: bool) -> bool:
    in_time = admin or case.get('deadline') != AFTER
    return has_ticket and in_time and case.get('room') != 'full'


def _expected_joins(
    run: T1Run, admin: bool, tickets: list[bool]
) -> dict[str, object]:
    unlocked = admin or run.case.get('lock') in {None, BEFORE}
    joins = [OK if (has and unlocked) else REFUSED for has in tickets[1:]]
    steps: dict[str, object] = {'joins': joins}
    if not run.is_team:
        return steps
    joined = 1 + joins.count(OK)
    if joined == len(tickets):
        steps['join beyond capacity'] = REFUSED
    steps['ready'] = OK if (admin or joined >= run.case['size']) else REFUSED
    return steps


def actual_registration(run: T1Run) -> dict[str, object]:
    steps: dict[str, object] = {}
    joins = [outcome for name, outcome in run.steps if name == 'join']
    for name, outcome in run.steps:
        if ':' not in name and name not in _START_STEPS and name != 'join':
            steps[name] = outcome
    if steps.get('register') == OK:
        steps['joins'] = joins
    return steps


# --- going live, check-in, drawing -------------------------------------------


def _counts_as_ready(run: T1Run, name: str) -> bool:
    status, members = run.before.get(name, ('', 0))
    if status != 'ready':
        return False
    return not run.is_team or members >= run.case['size']


def expected_start(run: T1Run) -> dict[str, object]:
    with_checkin = run.case['checkin'] != CHECKIN_OFF
    site_way = run.case['way'] == 'site'
    subject_ready = run.before.get('subject', ('', 0))[0] == 'ready'
    ready = [name for name in run.before if _counts_as_ready(run, name)]
    expected: dict[str, object] = {}
    if with_checkin and run.subject is not None and site_way:
        expected[CHECK_IN] = OK if subject_ready else REFUSED
    expected[GO_LIVE] = OK if _can_go_live(run, ready) else REFUSED
    if expected[GO_LIVE] == REFUSED:
        return expected
    if with_checkin and subject_ready and not site_way:
        expected[CHECK_IN] = OK
    subject_checked_in = expected.get(CHECK_IN) == OK
    expected.update(
        _expected_draw(run, ready, with_checkin, subject_checked_in)
    )
    return expected


def _can_go_live(run: T1Run, ready: list[str]) -> bool:
    # "Teams that count as ready must have a valid size": a ready team
    # below its size stops going live (read literally, not as "is not
    # counted").
    undersized = any(
        run.before[name][0] == 'ready' and not _counts_as_ready(run, name)
        for name in run.before
    )
    return len(ready) >= 2 and not undersized


def _expected_draw(
    run: T1Run, ready: list[str], with_checkin: bool, subject_checked_in: bool
) -> dict[str, object]:
    checked_in = {'other'} | ({'subject'} if subject_checked_in else set())
    drawn = sorted(
        name for name in ready if not with_checkin or name in checked_in
    )
    if len(drawn) < 2:
        return {'draw': OPEN}
    expected: dict[str, object] = {'draw': OK, 'drawn': drawn}
    if run.case['checkin'] == CHECKIN_SOME_MISSED:
        expected['late'] = 'missed'
    return expected


def actual_start(run: T1Run, state: dict) -> dict[str, object]:
    actual: dict[str, object] = {
        name: outcome for name, outcome in run.steps if name in _START_STEPS
    }
    if actual.get('draw') is None:
        return actual
    if expected_start(run).get('draw') == OPEN:
        actual['draw'] = OPEN
        return actual
    if actual['draw'] == OK:
        actual['drawn'] = state['drawn']
        if run.case['checkin'] == CHECKIN_SOME_MISSED:
            actual['late'] = state['entrants'].get('late', {}).get('checkin')
    return actual


# --- coins --------------------------------------------------------------------


def expected_coins(run: T1Run, state: dict) -> dict[str, int]:
    """Coins spent per entrant: the number of payers × the cost."""
    if run.case['coins'] == COINS_OFF:
        return {}
    every_member = run.case['coins'][0] == CoinChargeMode.all_members
    refunded = _refunded_at_start(run)
    result = {}
    for name in ('subject', 'other', 'late'):
        entrant = state['entrants'].get(name)
        if entrant is None:
            continue
        payers = entrant['members'] if (every_member and run.is_team) else 1
        result[name] = 0 if name in refunded else -COIN_COST * payers
    return result


def _refunded_at_start(run: T1Run) -> set[str]:
    """Who gets the coins back when the tournament starts: a team not
    ready when it goes live, and with the rule "until the first own
    match" a ready participant left out of the drawing because it
    missed the check-in."""
    start = expected_start(run)
    if start.get(GO_LIVE) != OK:
        return set()
    refunded = set()
    if run.is_team:
        refunded = {
            name
            for name, (status, _members) in run.before.items()
            if status != 'ready'
        }
    late_policy = run.case['coins'][1] == CoinRefundPolicy.until_first_match
    if late_policy and start.get('draw') == OK:
        refunded |= {
            name
            for name in run.before
            if _counts_as_ready(run, name) and name not in start['drawn']
        }
    return refunded


def actual_coins(run: T1Run, state: dict) -> dict[str, int]:
    if run.case['coins'] == COINS_OFF:
        return {}
    return {
        name: state['entrants'][name]['coins']
        for name in ('subject', 'other', 'late')
        if name in state['entrants']
    }


# --- end state ----------------------------------------------------------------


def read_state(run: T1Run) -> dict:
    db.session.expire_all()
    names = {pid: name for name, pid in entrants(run).items()}
    drawn_ids = db.session.scalars(
        select(DbTournamentMatchSlot.participant_id)
        .join(DbTournamentMatch)
        .filter(DbTournamentMatch.tournament_id == run.tournament.id)
        .filter(DbTournamentMatchSlot.participant_id.is_not(None))
    ).all()
    paid = _coins_per_user(run)
    users = {
        'subject': run.subject_users,
        'other': run.other_users,
        'late': run.late_users,
    }
    return {
        'tournament': _tournament(run),
        'entrants': {
            name: _entrant(pid, users[name], paid)
            for name, pid in entrants(run).items()
            if name in users
        },
        'drawn': sorted({names.get(pid, 'outsider') for pid in drawn_ids}),
        'steps': [list(step) for step in run.steps],
        'before': {name: list(value) for name, value in run.before.items()},
    }


# The columns of the tournament the subspace sets; moments only as set
# or not (the clock of a run is not part of its state).
TOURNAMENT_COLUMNS = (
    'status', 'team_size', 'substitute_count', 'participant_limit',
    'coin_cost', 'coin_charge_mode', 'coin_refund_policy',
)  # fmt: skip
MOMENT_COLUMNS = (
    'registration_deadline', 'roster_lock_at', 'checkin_open_at',
    'checkin_close_at',
)  # fmt: skip


def _tournament(run: T1Run) -> dict:
    db_tournament = db.session.get(DbTournament, run.tournament.id)
    values = {name: getattr(db_tournament, name) for name in TOURNAMENT_COLUMNS}
    values |= {
        name: getattr(db_tournament, name) is not None
        for name in MOMENT_COLUMNS
    }
    return values


def _entrant(participant_id, users: list, paid: dict) -> dict:
    db_participant = db.session.get(DbTournamentParticipant, participant_id)
    roles = db.session.scalars(
        select(DbTournamentTeamMember.role).filter_by(
            participant_id=participant_id
        )
    ).all()
    return {
        'status': db_participant.status,
        'checkin': db_participant.checkin_state,
        'members': len(users),
        'roles': {role: roles.count(role) for role in sorted(set(roles))},
        'coins': sum(paid.get(user.id, 0) for user in users),
    }


def _coins_per_user(run: T1Run) -> dict:
    paid: dict = {}
    for entry in db.session.scalars(
        select(DbTournamentCoinLedgerEntry).filter_by(
            reference_type='tournament', reference_id=str(run.tournament.id)
        )
    ):
        paid[entry.user_id] = paid.get(entry.user_id, 0) + entry.amount_delta
    return paid


def t1_violations(run: T1Run) -> tuple[dict[str, list[str]], dict]:
    """Violations per check, and the end state for the result book."""
    state = read_state(run)
    checks = (
        (
            't1_registration',
            expected_registration(run),
            actual_registration(run),
        ),
        ('t1_start', expected_start(run), actual_start(run, state)),
        ('t1_coins', expected_coins(run, state), actual_coins(run, state)),
    )
    violations = {
        check: [f'expected {expected}, got {actual}']
        for check, expected, actual in checks
        if expected != actual
    }
    return violations, state
