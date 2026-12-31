"""
Completeness proof N14, pages: the comparing time sites of the site and
admin pages at their boundary – the roster lock on the team page, the
tournament page and the admin view, and "today" in the timetable at
the change of day, in winter and in summer time.

Target (from `docs/features/tournament/` and the docstrings):

-   "From this time on" the rosters are locked (`roster_lock.py`): the
    pages show the lock from the lock time on, and the tournament page
    offers no team registration from then on.
-   The timetable shows "which round of which tournament is played when,
    for the whole party or a single day" (`playing.rst`). Its times are
    shown in the time zone of the site (`Europe/Berlin` in the tests),
    so a day – the one picked without a choice, the one marked "today",
    and the one a round is listed under – begins at midnight there,
    not at midnight UTC.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select, update

from byceps.database import db
from byceps.services.party.dbmodels import DbParty
from byceps.services.tournament import (
    match_generation,
    registration_service,
    stage_service,
    team_captain_service,
    tournament_lifecycle_service,
)
from byceps.services.tournament.models import RegistrationMode, StageType

from tests.helpers import generate_token, http_client

from .determinism import AFTER, AT, BEFORE
from .permission_requests import build_url
from .permission_world import create_tournament
from .proof_findings import TIME_FINDINGS
from .proof_known import assert_proof
from .time_boundary import (
    at_boundary,
    BOUNDARY,
    find_value,
    moment,
    PHASES,
    rendered_contexts,
    set_tournament_times,
)


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]

HOUR = timedelta(hours=1)
SITE = 'byceps/services/tournament/blueprints/site/'
ADMIN = 'byceps/services/tournament/blueprints/admin/'
TEAM_PAGE = SITE + 'routes_teams.py:_build_team_view_context'
REGISTRATION_STATE = SITE + 'user_state_roster_lock.py:build_roster_lock_state'
ADMIN_VIEW = ADMIN + 'routes_tournament_view.py:_finish_view_context'
# The selected day and the "today" mark both read the clock through the
# local day of the timetable.
SELECTED_DAY = SITE + 'timetable_days.py:get_local_today'
AGENDA_DAYS = SELECTED_DAY

LOCKED = {BEFORE: False, AT: True, AFTER: True}

# Midnight in Berlin, in UTC: the night to Sunday, 28 March 2027 (still
# winter time, UTC+1), and the night to Monday, 29 March 2027 (the
# first one in summer time, UTC+2).
DAY_CHANGES = {
    'winter': (datetime(2027, 3, 27, 23, 0, 0), date(2027, 3, 28)),
    'summer': (datetime(2027, 3, 28, 22, 0, 0), date(2027, 3, 29)),
}
PARTY_STARTS_AT = datetime(2027, 3, 26, 8, 0, 0)
PARTY_ENDS_AT = datetime(2027, 3, 31, 18, 0, 0)


def _check(case_id: str, violations: list[str]) -> None:
    assert_proof(case_id, violations, TIME_FINDINGS)


def _expect(label: str, actual, expected: dict) -> list[str]:
    if actual == expected[label]:
        return []
    return [f'{label} the boundary: got {actual}, expected {expected[label]}']


def _get(env, app: str, rule: str, values: dict, user=None, query=''):
    url = build_url(app, rule, values) + query
    user_id = user.id if user is not None else None
    with rendered_contexts(env.apps[app]) as contexts:
        with http_client(env.apps[app], user_id=user_id) as client:
            response = client.get(url)
    assert response.status_code == 200, f'{url}: {response.status_code}'
    return contexts


# --- roster lock --------------------------------------------------------------


def _team_tournament(env):
    tournament = create_tournament(
        env.site_party, env.cast.admin, RegistrationMode.team
    )
    return tournament


def _lock_at_boundary(tournament) -> None:
    set_tournament_times(
        tournament.id,
        registration_deadline=BOUNDARY + HOUR,
        roster_lock_at=BOUNDARY,
        starts_at=BOUNDARY + 2 * HOUR,
    )


@pytest.mark.parametrize('label', PHASES)
def test_team_page_roster_lock(permission_env, label):
    env = permission_env
    tournament = _team_tournament(env)
    captain = env.cast.roles['ticket_not_in_tournament']
    team = team_captain_service.create_team_for_captain(
        env.site_party.id, tournament.id, captain, 'Page ' + generate_token()
    ).unwrap()
    _lock_at_boundary(tournament)
    with at_boundary(TEAM_PAGE, label, moment(label)):
        contexts = _get(
            env,
            'site',
            '/tournaments/<slug>/teams/<uuid:participant_id>',
            {'slug': tournament.slug, 'participant_id': team.id},
            user=captain,
        )
    locked = find_value(contexts, 'roster_locked')
    _check(f'team_page_roster_lock.{label}', _expect(label, locked, LOCKED))


@pytest.mark.parametrize('label', PHASES)
def test_tournament_page_roster_lock(permission_env, label):
    env = permission_env
    tournament = _team_tournament(env)
    _lock_at_boundary(tournament)
    with at_boundary(REGISTRATION_STATE, label, moment(label)):
        contexts = _get(
            env,
            'site',
            '/tournaments/<slug>',
            {'slug': tournament.slug},
            user=env.cast.players['newcomer'],
        )
    state = find_value(contexts, 'registration_state')
    expected = {BEFORE: True, AT: False, AFTER: False}
    _check(
        f'tournament_page_roster_lock.{label}',
        _expect(label, state['can_register_team'], expected),
    )


@pytest.mark.parametrize('label', PHASES)
def test_admin_view_roster_lock(permission_env, label):
    env = permission_env
    tournament = _team_tournament(env)
    _lock_at_boundary(tournament)
    with at_boundary(ADMIN_VIEW, label, moment(label)):
        contexts = _get(
            env,
            'admin',
            '/tournaments/for_party/<party_id>/tournaments/<uuid:tournament_id>',
            {'party_id': env.site_party.id, 'tournament_id': tournament.id},
            user=env.cast.admin,
        )
    locked = find_value(contexts, 'roster_locked')
    _check(f'admin_view_roster_lock.{label}', _expect(label, locked, LOCKED))


# --- timetable: change of day ---------------------------------------------------


@contextmanager
def _party_dates(party_id, starts_at: datetime, ends_at: datetime) -> Iterator:
    """Move the shared party to the given dates for the block."""
    previous = db.session.execute(
        select(DbParty.starts_at, DbParty.ends_at).filter_by(id=party_id)
    ).one()
    _set_party_dates(party_id, starts_at, ends_at)
    try:
        yield
    finally:
        _set_party_dates(party_id, *previous)


def _set_party_dates(party_id, starts_at: datetime, ends_at: datetime) -> None:
    db.session.execute(
        update(DbParty)
        .filter_by(id=party_id)
        .values(starts_at=starts_at, ends_at=ends_at)
    )
    db.session.commit()


def _timetable(env, query: str = '') -> dict:
    contexts = _get(env, 'site', '/tournaments/timetable', {}, query=query)
    return find_value(contexts, 'timetable')


def _day_moment(season: str, label: str) -> datetime:
    return moment(label, DAY_CHANGES[season][0])


@pytest.mark.parametrize('season', sorted(DAY_CHANGES))
@pytest.mark.parametrize('label', PHASES)
def test_timetable_selected_day(permission_env, season, label):
    """Without a choice, the timetable shows today."""
    env = permission_env
    new_day = DAY_CHANGES[season][1]
    with _party_dates(env.site_party.id, PARTY_STARTS_AT, PARTY_ENDS_AT):
        with at_boundary(SELECTED_DAY, label, _day_moment(season, label)):
            timetable = _timetable(env)
    expected = {
        BEFORE: new_day - timedelta(days=1),
        AT: new_day,
        AFTER: new_day,
    }
    _check(
        f'timetable_selected_day.{season}.{label}',
        _expect(label, timetable['selected_day'], expected),
    )


@pytest.mark.parametrize('season', sorted(DAY_CHANGES))
@pytest.mark.parametrize('label', PHASES)
def test_timetable_today_mark(permission_env, season, label):
    """The day picked in the timetable is marked "today" while it is
    today."""
    env = permission_env
    new_day = DAY_CHANGES[season][1]
    with _party_dates(env.site_party.id, PARTY_STARTS_AT, PARTY_ENDS_AT):
        with at_boundary(AGENDA_DAYS, label, _day_moment(season, label)):
            timetable = _timetable(env, f'?day={new_day.isoformat()}')
    is_today = timetable['agenda_days'][0]['is_today']
    _check(
        f'timetable_today_mark.{season}.{label}',
        _expect(label, is_today, {BEFORE: False, AT: True, AFTER: True}),
    )


def _scheduled_tournament(env, starts_at: datetime):
    """A published duel tournament of two players whose first round
    starts at `starts_at`."""
    party, admin = env.site_party, env.cast.admin
    tournament = create_tournament(party, admin, RegistrationMode.solo)
    for player in (env.cast.players['x1'], env.cast.players['x2']):
        registration_service.register_user(
            party.id, tournament.id, player
        ).unwrap()
    set_tournament_times(tournament.id, starts_at=starts_at)
    stage = stage_service.create_stage(
        party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination,
            name='Night',
            settings={'match_duration_minutes': 30},
        ),
        admin,
    ).unwrap()
    tournament_lifecycle_service.publish_tournament(
        party.id, tournament.id, admin
    ).unwrap()
    match_generation.generate_stage_matches(
        party.id, tournament.id, stage.id, admin
    ).unwrap()
    return tournament


@pytest.mark.parametrize('season', sorted(DAY_CHANGES))
def test_timetable_round_after_midnight(permission_env, season):
    """A round that starts half an hour after midnight (site time) is
    listed under the new day, not under the day before."""
    env = permission_env
    midnight, new_day = DAY_CHANGES[season]
    tournament = _scheduled_tournament(env, midnight + timedelta(minutes=30))
    listed = {}
    with _party_dates(env.site_party.id, PARTY_STARTS_AT, PARTY_ENDS_AT):
        for day in (new_day - timedelta(days=1), new_day):
            timetable = _timetable(env, f'?day={day.isoformat()}')
            listed[day] = any(
                item['tournament'].id == tournament.id
                for agenda_day in timetable['agenda_days']
                for item in agenda_day['items']
            )
    expected = {new_day - timedelta(days=1): False, new_day: True}
    violations = [
        f'listed under {day}: {listed[day]}, expected {wanted}'
        for day, wanted in expected.items()
        if listed[day] != wanted
    ]
    _check(f'timetable_round_after_midnight.{season}', violations)
