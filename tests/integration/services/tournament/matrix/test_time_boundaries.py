"""
Completeness proof N14, services: every comparing time site at its
boundary – one second before, at, and one second after the moment it
compares with (registration deadline, roster lock, check-in window,
confirmation deadline, five-minute start, metrics window).

Target (from `docs/features/tournament/` and the docstrings):

-   "New registrations are possible until this time": open at the
    deadline, closed one second after.
- "From this time on" the rosters are locked: locked at the lock time.
-   Check-in "starts" at its start and is open "until" its end (as with
    the registration deadline, the end belongs to the window).
-   A result the other side "does not react to within 15 minutes" goes
    to admin review: not at the deadline, one second after. A
    confirmation at the deadline still counts.
-   The first round of an automatic generation starts "now, rounded up
    to five minutes".

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import timedelta

import pytest

from byceps.database import db
from byceps.services.tournament import (
    builder_auto_generation,
    checkin_service,
    confirmation_timeout,
    match_queries,
    metrics_service,
    observability_service,
    registration_service,
    result_service,
    stage_service,
    team_captain_service,
    tournament_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentStage,
)
from byceps.services.tournament.checkin_service import CheckinPhase
from byceps.services.tournament.models import (
    MatchState,
    RegistrationMode,
    StageType,
)

from tests.helpers import generate_token

from .determinism import AFTER, AT, BEFORE, frozen_clock
from .permission_world import create_tournament, go_live, match_of
from .proof_findings import TIME_FINDINGS
from .proof_known import assert_proof
from .time_boundary import (
    at_boundary,
    BOUNDARY,
    moment,
    PHASES,
    set_tournament_times,
    site,
)


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]

HOUR = timedelta(hours=1)
CONFIRMATION_TIME = timedelta(minutes=15)
REGISTRATION = site('tourney_registration_checks.py', '_get_tournament_refusal')
ROSTER_LOCK = site('roster_lock.py', 'get_roster_lock_error')
CHECKIN = site('checkin_service.py', 'get_checkin_phase')
RESOLVE = site('confirmation_timeout.py', 'resolve_pending_confirmations')
REPORT = site('result_service.py', '_apply_report')
ROUND_STARTS = site('builder_auto_generation.py', '_get_round_starts_now')
METRICS = site('metrics_service.py', 'collect_metrics')


def _check(case_id: str, violations: list[str]) -> None:
    assert_proof(case_id, violations, TIME_FINDINGS)


def _expect(label: str, actual, expected: dict) -> list[str]:
    wanted = expected[label]
    allowed = wanted if isinstance(wanted, set) else {wanted}
    if actual in allowed:
        return []
    return [f'{label} the boundary: got {actual}, expected {wanted}']


def _tournament(env, mode: RegistrationMode):
    return create_tournament(env.site_party, env.cast.admin, mode)


# --- registration deadline, roster lock ---------------------------------------


@pytest.mark.parametrize('label', PHASES)
def test_registration_deadline(permission_env, label):
    env = permission_env
    tournament = _tournament(env, RegistrationMode.solo)
    set_tournament_times(
        tournament.id,
        registration_deadline=BOUNDARY,
        roster_lock_at=None,
        starts_at=BOUNDARY + HOUR,
    )
    user = env.cast.roles['ticket_not_in_tournament']
    with at_boundary(REGISTRATION, label, moment(label)):
        result = registration_service.register_user(
            env.site_party.id, tournament.id, user
        )
    expected = {BEFORE: True, AT: True, AFTER: False}
    _check(
        f'registration_deadline.{label}',
        _expect(label, result.is_ok(), expected),
    )


@pytest.mark.parametrize('label', PHASES)
def test_roster_lock(permission_env, label):
    env = permission_env
    tournament = _tournament(env, RegistrationMode.team)
    set_tournament_times(
        tournament.id,
        registration_deadline=BOUNDARY,
        roster_lock_at=BOUNDARY,
        starts_at=BOUNDARY + HOUR,
    )
    captain = env.cast.roles['ticket_not_in_tournament']
    with at_boundary(ROSTER_LOCK, label, moment(label)):
        result = team_captain_service.create_team_for_captain(
            env.site_party.id,
            tournament.id,
            captain,
            'Lock ' + generate_token(),
        )
    expected = {BEFORE: True, AT: False, AFTER: False}
    _check(f'roster_lock.{label}', _expect(label, result.is_ok(), expected))


# --- check-in window ----------------------------------------------------------


CHECKIN_EXPECTED = {
    'opens': {
        BEFORE: CheckinPhase.before,
        AT: CheckinPhase.open,
        AFTER: CheckinPhase.open,
    },
    'ends': {
        BEFORE: CheckinPhase.open,
        AT: CheckinPhase.open,
        AFTER: CheckinPhase.closed,
    },
}


@pytest.mark.parametrize('edge', sorted(CHECKIN_EXPECTED))
@pytest.mark.parametrize('label', PHASES)
def test_checkin_window(permission_env, edge, label):
    env = permission_env
    tournament = _tournament(env, RegistrationMode.solo)
    set_tournament_times(
        tournament.id,
        checkin_open_at=BOUNDARY,
        checkin_close_at=BOUNDARY + HOUR,
    )
    tournament = tournament_service.find_tournament_for_party(
        env.site_party.id, tournament.id
    )
    boundary = BOUNDARY if edge == 'opens' else BOUNDARY + HOUR
    with at_boundary(CHECKIN, label, moment(label, boundary)):
        phase = checkin_service.get_checkin_phase(tournament)
    _check(
        f'checkin_{edge}.{label}',
        _expect(label, phase, CHECKIN_EXPECTED[edge]),
    )


# --- confirmation deadline ---------------------------------------------------


def _pending_match(env):
    """A duel match of two solo players in which player 1 reported a
    win at `BOUNDARY` minus the confirmation time."""
    party, admin = env.site_party, env.cast.admin
    tournament = _tournament(env, RegistrationMode.solo)
    players = [env.cast.roles['solo_participant'], env.cast.players['x1']]
    ids = [
        registration_service.register_user(party.id, tournament.id, p)
        .unwrap()
        .id
        for p in players
    ]
    go_live(party, tournament, admin, generate=True)
    match = match_of(party, tournament, ids[0])
    reporter_slot = _slot_of(match.id, ids[0])
    with frozen_clock(BOUNDARY - CONFIRMATION_TIME):
        _report(party, tournament, match, players[0], reporter_slot)
    return party, tournament, match, players, reporter_slot


def _slot_of(match_id, participant_id) -> int:
    slots = match_queries.get_match_slots({match_id})[match_id]
    return next(s.slot_no for s in slots if s.participant_id == participant_id)


def _report(party, tournament, match, user, winner_slot: int):
    points = {'1': 1, '2': 1}
    points[str(winner_slot)] = 2
    return result_service.report_result(
        party.id,
        tournament.id,
        match.id,
        result_service.ResultSubmission(
            actor_user_id=user.id,
            idempotency_key='t-' + generate_token(),
            winner_slot=winner_slot,
            score={'display': f'{points["1"]}:{points["2"]}', 'slots': points},
        ),
    )


def _match_state(match_id) -> tuple[str, object]:
    db.session.expire_all()
    db_match = db.session.get(DbTournamentMatch, match_id)
    return db_match.state, db_match.confirmation_deadline_at


@pytest.mark.parametrize('label', PHASES)
def test_confirmation_deadline_timer(permission_env, label):
    _, _, match, _, _ = _pending_match(permission_env)
    state, deadline = _match_state(match.id)
    violations = []
    if deadline != BOUNDARY:
        violations.append(f'deadline {deadline}, expected {BOUNDARY}')
    with at_boundary(RESOLVE, label, moment(label)):
        confirmation_timeout.resolve_pending_confirmations()
    state, _ = _match_state(match.id)
    expected = {
        BEFORE: MatchState.pending_confirmation.value,
        AT: MatchState.pending_confirmation.value,
        AFTER: MatchState.needs_admin_review.value,
    }
    violations += _expect(label, state, expected)
    _check(f'confirmation_timer.{label}', violations)


@pytest.mark.parametrize('label', PHASES)
def test_confirmation_at_deadline(permission_env, label):
    party, tournament, match, players, winner_slot = _pending_match(
        permission_env
    )
    with at_boundary(REPORT, label, moment(label)):
        result = _report(party, tournament, match, players[1], winner_slot)
    state, _ = _match_state(match.id)
    # After the deadline, the timer decides; until it ran, a
    # confirmation may still count (assumption, not documented).
    expected = {
        BEFORE: MatchState.completed.value,
        AT: MatchState.completed.value,
        AFTER: {
            MatchState.completed.value,
            MatchState.needs_admin_review.value,
        },
    }
    violations = [] if result.is_ok() else [f'refused: {result.unwrap_err()}']
    violations += _expect(label, state, expected)
    _check(f'confirmation_at_deadline.{label}', violations)


# --- first round of an automatic generation -----------------------------------


FIVE_MINUTE_MARK = BOUNDARY + timedelta(minutes=5)


@pytest.mark.parametrize('label', PHASES)
def test_first_round_start(permission_env, label):
    env = permission_env
    tournament = _tournament(env, RegistrationMode.solo)
    set_tournament_times(tournament.id, starts_at=BOUNDARY)
    stage = stage_service.create_stage(
        env.site_party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination,
            name='Timed',
            settings={'match_duration_minutes': 30},
        ),
        env.cast.admin,
    ).unwrap()
    db_stage = db.session.get(DbTournamentStage, stage.id)
    with at_boundary(ROUND_STARTS, label, moment(label, FIVE_MINUTE_MARK)):
        starts = builder_auto_generation._get_round_starts_now(
            tournament.id, db_stage
        )
    later = FIVE_MINUTE_MARK + timedelta(minutes=5)
    expected = {BEFORE: FIVE_MINUTE_MARK, AT: FIVE_MINUTE_MARK, AFTER: later}
    _check(
        f'first_round_start.{label}',
        _expect(label, (starts or {}).get(1), expected),
    )


# --- metrics window -----------------------------------------------------------


METRICS_WINDOW = timedelta(minutes=5)


@pytest.mark.parametrize('label', PHASES)
def test_metrics_window(permission_env, label):
    endpoint = 'proof-' + generate_token()
    with frozen_clock(BOUNDARY - METRICS_WINDOW):
        observability_service.record_api_request_metric(
            endpoint=endpoint, method='GET', status_code=200, duration_ms=5
        )
    with at_boundary(METRICS, label, moment(label)):
        metrics = list(metrics_service.collect_metrics())
    counted = any(
        label_.value == endpoint
        for metric in metrics
        for label_ in metric.labels
    )
    # "The last five minutes": the request is in the window before the
    # boundary and out of it after; exactly at it, either is fine.
    expected = {BEFORE: True, AT: {True, False}, AFTER: False}
    _check(f'metrics_window.{label}', _expect(label, counted, expected))
