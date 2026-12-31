"""
Crossing, subspace T1: the run of one case – create the tournament,
register the entrant under test and a second one, check in, go live,
end the check-in, draw (see `crossing_t1.py`). Every step notes what
it got (`T1Run.steps`); the end state is read from the database.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from flask_babel import force_locale
from sqlalchemy import func, select

from byceps.database import db
from byceps.services.ticketing import (
    ticket_creation_service,
    ticket_user_management_service,
)
from byceps.services.tournament import (
    checkin_service,
    coin_service,
    match_generation,
    participant_admin_addition,
    participant_admin_service,
    registration_service,
    stage_service,
    team_admin_service,
    team_captain_service,
    team_invite_service,
    tournament_lifecycle_service,
    tournament_queries,
    tournament_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentParticipant,
    DbTournamentTeamMember,
)
from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
    NewTeam,
    ParticipantStatus,
    RegistrationMode,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token

from tests.integration.services.tournament.service_test_helpers import (
    _invite_code,
)
from .cases import CHECKIN_OFF, CHECKIN_SOME_MISSED
from .crossing import CrossCase
from .crossing_t1 import AFTER, AT, BEFORE, COINS_OFF
from .determinism import frozen_clock
from .driver_setup import COIN_AMOUNT_PER_TICKET, COIN_COST
from .lifecycle import MESSAGE_LOCALE


FULL_LIMIT = 8
OFFSETS = {BEFORE: -1, AT: 0, AFTER: 1}
LOCK_AFTER_DEADLINE = timedelta(seconds=10)


@dataclass(kw_only=True)
class T1Run:
    case: CrossCase
    env: Any
    party: Any = None
    tournament: Any = None
    category: Any = None
    steps: list[tuple[str, str]] = field(default_factory=list)
    subject: Any = None  # participant ID of the entrant under test
    subject_users: list = field(default_factory=list)
    other: Any = None
    other_users: list = field(default_factory=list)
    late: Any = None  # a second complete entrant that misses the check-in
    late_users: list = field(default_factory=list)
    fillers: list = field(default_factory=list)
    # status and number of members of every entrant before the check-in
    before: dict[str, tuple[str, int]] = field(default_factory=dict)

    def note(self, step: str, result) -> bool:
        ok = result.is_ok()
        self.steps.append((step, 'ok' if ok else 'refused'))
        return ok

    @property
    def is_team(self) -> bool:
        return self.case['mode'] == 'team'


def run_t1(case: CrossCase, env) -> T1Run:
    run = T1Run(case=case, env=env)
    with force_locale(MESSAGE_LOCALE):
        _set_up(run)
        _fill_up(run)
        _register_subject(run)
        run.other, run.other_users = _register_complete(run, 'other')
        if run.case['checkin'] == CHECKIN_SOME_MISSED:
            run.late, run.late_users = _register_complete(run, 'late')
        run.before = _snapshot(run)
        _check_in_and_start(run)
    return run


# --- set-up ------------------------------------------------------------------


def _set_up(run: T1Run) -> None:
    case, env = run.case, run.env
    run.party = env.make_party()
    if case['coins'] != COINS_OFF:
        assert coin_service.configure_coin_settings(
            run.party.id, env.admin, enabled=True,
            default_coin_amount=COIN_AMOUNT_PER_TICKET,
            ticket_category_coin_amounts={},
        ).is_ok()  # fmt: skip
    run.category = env.make_ticket_category(
        run.party.id, 'T1-' + generate_token()
    )
    run.tournament = tournament_service.create_tournament(
        run.party.id, 't1-' + generate_token().lower(), env.admin,
        _field_values(case),
    ).unwrap()  # fmt: skip
    stage_service.create_stage(
        run.party.id, run.tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination, name='Start', settings={}
        ),
        env.admin,
    ).unwrap()  # fmt: skip


def deadline_of(run: T1Run) -> datetime:
    return run.tournament.registration_deadline


def _field_values(case: CrossCase) -> TournamentFieldValues:
    now = datetime.utcnow().replace(microsecond=0)
    charge, refund = (
        (CoinChargeMode.captain_only, CoinRefundPolicy.until_first_match)
        if case['coins'] == COINS_OFF
        else case['coins']
    )
    timed = case['block'] == 'time'
    with_checkin = case['checkin'] != CHECKIN_OFF
    return TournamentFieldValues(
        title='T1 ' + case.id,
        mode=TournamentMode.duel,
        registration_mode=(
            RegistrationMode.team
            if case['mode'] == 'team'
            else RegistrationMode.solo
        ),
        registration_deadline=now + timedelta(hours=1) if timed else None,
        roster_lock_at=now + timedelta(hours=1) + LOCK_AFTER_DEADLINE
        if timed else None,
        starts_at=now + timedelta(days=1),
        checkin_open_at=now - timedelta(hours=1) if with_checkin else None,
        checkin_close_at=now + timedelta(hours=2) if with_checkin else None,
        team_size=case['size'],
        substitute_count=case['substitutes'],
        participant_limit=FULL_LIMIT if case.get('room') == 'full' else 16,
        coin_cost=0 if case['coins'] == COINS_OFF else COIN_COST,
        coin_charge_mode=charge,
        coin_refund_policy=refund,
    )  # fmt: skip


def _player(run: T1Run, *, ticket: bool = True):
    user = run.env.make_user('T1' + generate_token())
    if ticket:
        ticket_obj = ticket_creation_service.create_ticket(run.category, user)
        assert ticket_user_management_service.appoint_user(
            ticket_obj.id, user, user
        ).is_ok()
    return user


def _fill_up(run: T1Run) -> None:
    """A full tournament: every place taken by players or by teams of
    just their captain."""
    if run.case.get('room') != 'full':
        return
    for _ in range(FULL_LIMIT):
        user = _player(run)
        if run.is_team:
            result = team_captain_service.create_team_for_captain(
                run.party.id,
                run.tournament.id,
                user,
                'Filler ' + generate_token(),
            )
        else:
            result = registration_service.register_user(
                run.party.id, run.tournament.id, user
            )
        run.fillers.append(result.unwrap().id)


# --- the entrant under test ---------------------------------------------------


def _moment(run: T1Run, name: str, base_of) -> Any:
    """The frozen moment of a step in the time block (or the real
    clock)."""
    value = run.case.get(name)
    if value is None:
        return None
    return base_of(run) + timedelta(seconds=OFFSETS[value])


def _clock(moment):
    return nullcontext() if moment is None else frozen_clock(moment)


def _register_subject(run: T1Run) -> None:
    case = run.case
    members = case['size'] + case['substitutes'] if run.is_team else 1
    tickets = [True] * members
    if not case['ticket']:
        tickets[-1] = False  # the last one to register has no ticket
    users = [_player(run, ticket=has) for has in tickets]
    admin_way = case['way'] == 'admin'
    with _clock(_moment(run, 'deadline', deadline_of)):
        created = _create(run, users[0], admin_way)
    if created is None:
        return
    run.subject, run.subject_users = created, [users[0]]
    lock_at = _moment(
        run, 'lock', lambda r: deadline_of(r) + LOCK_AFTER_DEADLINE
    )
    with _clock(lock_at):
        for user in users[1:]:
            if _join(run, user, admin_way, 'join'):
                run.subject_users.append(user)
        if run.is_team and len(run.subject_users) == members:
            _join(run, _player(run), admin_way, 'join beyond capacity')
    if run.is_team:
        _make_ready(run, admin_way)


def _create(run: T1Run, user, admin_way: bool):
    party_id, tournament_id, admin = (
        run.party.id,
        run.tournament.id,
        run.env.admin,
    )
    name = 'Team ' + generate_token()
    if not run.is_team:
        result = (
            participant_admin_addition.add_user_participant_by_admin(
                party_id, tournament_id, user, admin
            )
            if admin_way
            else registration_service.register_user(
                party_id, tournament_id, user
            )
        )
    elif admin_way:
        result = team_admin_service.create_team_by_admin(
            party_id, tournament_id, NewTeam(name=name), user, admin
        )
    else:
        result = team_captain_service.create_team_for_captain(
            party_id, tournament_id, user, name
        )
    return result.unwrap().id if run.note('register', result) else None


def _join(run: T1Run, user, admin_way: bool, step: str) -> bool:
    party_id, tournament_id = run.party.id, run.tournament.id
    if admin_way:
        result = team_admin_service.add_team_member_by_admin(
            party_id, tournament_id, run.subject, user, run.env.admin
        )
    else:
        result = team_invite_service.join_team_by_invite_code(
            party_id, tournament_id, _invite_code(run.subject), user
        )
    return run.note(step, result)


def _make_ready(run: T1Run, admin_way: bool) -> None:
    if admin_way:
        result = participant_admin_service.set_participant_status(
            run.party.id, run.tournament.id, run.subject,
            ParticipantStatus.ready, run.env.admin,
        )  # fmt: skip
    else:
        result = team_captain_service.set_managed_team_ready_state(
            run.party.id, run.tournament.id, run.subject,
            run.subject_users[0], ready=True,
        )  # fmt: skip
    run.note('ready', result)


# --- the second entrant, check-in, start ------------------------------------


def _register_complete(run: T1Run, name: str) -> tuple[Any, list]:
    """A complete entrant with tickets, registered on the site; a team
    is marked as ready by its captain."""
    case = run.case
    count = case['size'] + case['substitutes'] if run.is_team else 1
    users = [_player(run) for _ in range(count)]
    party_id, tournament_id = run.party.id, run.tournament.id
    if not run.is_team:
        result = registration_service.register_user(
            party_id, tournament_id, users[0]
        )
        return (
            (result.unwrap().id, users)
            if run.note(f'{name}: register', result)
            else (None, [])
        )
    result = team_captain_service.create_team_for_captain(
        party_id, tournament_id, users[0], f'{name} ' + generate_token()
    )
    if not run.note(f'{name}: register', result):
        return None, []
    team_id = result.unwrap().id
    for user in users[1:]:
        run.note(f'{name}: join', team_invite_service.join_team_by_invite_code(
            party_id, tournament_id, _invite_code(team_id), user
        ))  # fmt: skip
    run.note(f'{name}: ready', team_captain_service.set_managed_team_ready_state(
        party_id, tournament_id, team_id, users[0], ready=True
    ))  # fmt: skip
    return team_id, users


def entrants(run: T1Run) -> dict[str, Any]:
    named = {'subject': run.subject, 'other': run.other, 'late': run.late}
    named |= {f'filler {i}': pid for i, pid in enumerate(run.fillers)}
    return {name: pid for name, pid in named.items() if pid is not None}


def _snapshot(run: T1Run) -> dict[str, tuple[str, int]]:
    db.session.expire_all()
    return {
        name: (
            db.session.get(DbTournamentParticipant, pid).status,
            _members(pid),
        )
        for name, pid in entrants(run).items()
    }


def _members(participant_id) -> int:
    return db.session.scalar(
        select(func.count(DbTournamentTeamMember.id)).filter_by(
            participant_id=participant_id
        )
    )


def _check_in_and_start(run: T1Run) -> None:
    party_id, tournament_id = run.party.id, run.tournament.id
    with_checkin = run.case['checkin'] != CHECKIN_OFF
    admin_way = run.case['way'] == 'admin'
    if with_checkin and run.subject is not None and not admin_way:
        run.note('check in', checkin_service.check_in(
            party_id, tournament_id, run.subject_users[0]
        ))  # fmt: skip
    if with_checkin and run.other is not None:
        run.note('other: check in', checkin_service.check_in(
            party_id, tournament_id, run.other_users[0]
        ))  # fmt: skip
    published = tournament_lifecycle_service.publish_tournament(
        party_id, tournament_id, run.env.admin
    )
    if not run.note('go live', published):
        return
    subject_ready = run.before.get('subject', ('', 0))[0] == 'ready'
    if with_checkin and admin_way and subject_ready:
        run.note('check in', checkin_service.set_checkin_by_admin(
            party_id, tournament_id, run.subject, True, run.env.admin
        ))  # fmt: skip
    _end_checkin_and_draw(run)


def _end_checkin_and_draw(run: T1Run) -> None:
    if run.case['checkin'] != CHECKIN_OFF:
        db_tournament = db.session.get(DbTournament, run.tournament.id)
        db_tournament.checkin_close_at = datetime.utcnow() - timedelta(
            seconds=1
        )
        db.session.commit()
    stage = tournament_queries.get_stages_for_tournament(
        run.party.id, run.tournament.id
    )[0]
    run.note('draw', match_generation.generate_stage_matches(
        run.party.id, run.tournament.id, stage.id, run.env.admin
    ))  # fmt: skip
