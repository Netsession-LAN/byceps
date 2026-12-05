"""
The head of the tournament pages shows where a tournament stands, the
overview offers exactly one next step for it, and the danger zone the
rare actions – per situation and per role.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime, timedelta
import re

import pytest
from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament import (
    result_service,
    stage_service,
    tournament_admin_service,
    tournament_lifecycle_service,
    tournament_publication,
)
from byceps.services.tournament.dbmodels import DbTournament, DbTournamentMatch
from byceps.services.tournament.models import MatchState

from tests.helpers import generate_token, log_in_user


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']


REFEREE_PERMISSIONS = {'admin.access', 'tournament.view', 'tournament.admin'}

# situation: (step of the bar, action of the next step for managers,
# targets in the danger zone). An action is "POST <URL end>" or
# "GET <URL end>"; only links to the tabs are shown to everyone.
SITUATIONS = {
    'draft': ('Entwurf', 'POST /open_registration', {'/cancel', '/delete'}),
    'registration_without_stage': (
        'Anmeldung',
        'GET ?tab=stages',
        {'/withdraw_publication', '/cancel', '/delete'},
    ),
    'registration_not_startable': (
        'Anmeldung',
        None,
        {'/withdraw_publication', '/cancel', '/delete'},
    ),
    'registration_startable': (
        'Anmeldung',
        'POST /publish',
        {'/withdraw_publication', '/cancel', '/delete'},
    ),
    'registration_deadline_passed': (
        'Anmeldung',
        'POST /publish',
        {'/withdraw_publication', '/cancel', '/delete'},
    ),
    'checkin_before_start': (
        'Check-in',
        'POST /publish',
        {'/withdraw_publication', '/cancel', '/delete'},
    ),
    'checkin_after_start': (
        'Check-in',
        'POST /checkin/end',
        {'/unpublish', '/cancel'},
    ),
    'running_with_decision': (
        'Spielbetrieb',
        'GET ?tab=matches',
        {'/unpublish', '/cancel'},
    ),
    'running_drawable': (
        'Spielbetrieb',
        'GET seeding',
        {'/unpublish', '/cancel'},
    ),
    'running_with_open_matches': (
        'Spielbetrieb',
        'GET ?tab=matches',
        {'/unpublish', '/cancel'},
    ),
    'running_all_played': (
        'Spielbetrieb',
        'POST /close',
        {'/unpublish', '/cancel'},
    ),
    'completed': ('Abgeschlossen', None, set()),
    'canceled': (None, None, {'/delete'}),
}

# what the next step says where it offers no action
REFUSALS = {
    'registration_not_startable': (
        'Es werden mindestens zwei bereite Teilnehmer benötigt.'
    ),
    'completed': 'Das Turnier ist abgeschlossen.',
    'canceled': 'Das Turnier ist abgesagt.',
}

LIST_LABELS = {
    'Entwurf': 'Entwurf',
    'Anmeldung': 'Anmeldung',
    'Check-in': 'Check-in',
    'Spielbetrieb': 'Spielbetrieb',
    'Abgeschlossen': 'Abgeschlossen',
    None: 'Abgesagt',
}

ROLES = ('manager', 'viewer', 'referee')


@pytest.fixture(scope='module')
def lifecycle_referee(make_admin):
    user = make_admin(REFEREE_PERMISSIONS)
    log_in_user(user.id)
    return user


@pytest.fixture(scope='module')
def clients(
    page_client, page_viewer_client, make_client, page_app, lifecycle_referee
):
    return {
        'manager': page_client,
        'viewer': page_viewer_client,
        'referee': make_client(page_app, user_id=lifecycle_referee.id),
    }


@pytest.fixture(scope='module')
def tourneys(page_make_tourney, page_manager, lifecycle_referee):
    """One tournament per situation, all made with the actions an admin
    takes."""
    now = datetime.utcnow()
    checkin_open = {
        'checkin_open_at': now - timedelta(hours=1),
        'checkin_close_at': now + timedelta(hours=1),
    }

    def unstarted(**kwargs):
        return page_make_tourney(publish=False, generate=False, **kwargs)

    tourneys = {
        'draft': unstarted(count=2),
        'registration_without_stage': unstarted(count=2),
        'registration_not_startable': unstarted(count=1),
        'registration_startable': unstarted(
            count=2, registration_deadline=now + timedelta(days=1)
        ),
        'registration_deadline_passed': unstarted(count=2),
        'checkin_before_start': unstarted(count=2, **checkin_open),
        'checkin_after_start': page_make_tourney(
            count=2, generate=False, **checkin_open
        ),
        'running_with_decision': page_make_tourney(count=2),
        'running_drawable': page_make_tourney(count=2, generate=False),
        'running_with_open_matches': page_make_tourney(count=2),
        'running_all_played': page_make_tourney(count=2),
        'completed': page_make_tourney(count=2),
        'canceled': page_make_tourney(count=2),
    }

    _prepare(tourneys, page_manager, now)
    for tourney in tourneys.values():
        tournament_admin_service.set_tournament_admin_user_ids(
            tourney.party.id,
            tourney.tournament.id,
            {lifecycle_referee.id},
            page_manager,
        ).unwrap()
    return tourneys


def _prepare(tourneys, manager, now) -> None:
    def ids(name):
        tourney = tourneys[name]
        return tourney.party.id, tourney.tournament.id

    tournament_publication.withdraw_publication(*ids('draft'), manager).unwrap()
    stage_service.delete_stage(
        *ids('registration_without_stage'),
        tourneys['registration_without_stage'].stage.id,
        manager,
    ).unwrap()
    _set_tournament(
        tourneys['registration_deadline_passed'],
        registration_deadline=now - timedelta(hours=1),
    )
    (match,) = tourneys['running_with_decision'].matches()
    _set_match_state(match, MatchState.needs_admin_review)
    for name in ('running_all_played', 'completed'):
        (match,) = tourneys[name].matches()
        _report_win(tourneys[name], match, manager)
    tournament_lifecycle_service.close_tournament(
        *ids('completed'), manager
    ).unwrap()
    tournament_lifecycle_service.cancel_tournament(
        *ids('canceled'), manager
    ).unwrap()


def _set_tournament(tourney, **values) -> None:
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tourney.tournament.id)
        .values(**values)
    )
    db.session.commit()


def _set_match_state(match, state: MatchState) -> None:
    db.session.execute(
        update(DbTournamentMatch)
        .where(DbTournamentMatch.id == match.id)
        .values(state=state.value)
    )
    db.session.commit()


def _report_win(tourney, match, manager) -> None:
    result_service.report_result(
        tourney.party.id,
        tourney.tournament.id,
        match.id,
        result_service.ResultSubmission(
            actor_user_id=manager.id,
            idempotency_key='lifecycle-' + generate_token(),
            winner_slot=1,
            actor_is_admin_or_referee=True,
        ),
    ).unwrap()


def _html(client, url) -> str:
    response = client.get(url)
    assert response.status_code == 200
    return response.get_data(as_text=True)


def _current_step(body: str) -> str | None:
    found = re.findall(
        r'wizard-step-link is-current[^"]*"[^>]*>\d+\. ([^<]+)<', body
    )
    assert len(found) <= 1, found
    return found[0] if found else None


def _section(body: str, start: str, end: str) -> str:
    begin = body.index(start)
    return body[begin : body.index(end, begin)]


def _next_step_actions(body: str) -> list[str]:
    box = _section(body, 'tournament-admin-next-step', '<div class="dimmed">')
    posts = [f'POST {a}' for a in re.findall(r'<form action="([^"]+)"', box)]
    links = [f'GET {a}' for a in re.findall(r'<a href="([^"]+)"', box)]
    return posts + links


def _danger_zone_targets(body: str) -> set[str]:
    if 'tournament-admin-danger-zone' not in body:
        return set()
    zone = _section(body, 'tournament-admin-danger-zone', '</details>')
    return {
        '/' + action.rsplit('/', 1)[1]
        for action in re.findall(r'<form action="([^"]+)"', zone)
    }


def _expected_action(situation: str, role: str) -> str | None:
    action = SITUATIONS[situation][1]
    if role == 'manager' or (action and '?tab=' in action):
        return action
    return None


@pytest.mark.parametrize('role', ROLES)
@pytest.mark.parametrize('situation', SITUATIONS)
def test_overview(clients, tourneys, situation, role):
    step, _, danger_targets = SITUATIONS[situation]
    body = _html(clients[role], tourneys[situation].url)

    assert _current_step(body) == step
    actions = _next_step_actions(body)
    expected = _expected_action(situation, role)
    if expected is None:
        assert actions == []
    else:
        (action,) = actions
        method, url_end = expected.split(' ')
        assert action.startswith(method + ' ')
        if url_end == 'seeding':
            # the stage in the tab "Seeding"
            assert '?tab=seeding&amp;stage_id=' in action
        else:
            assert action.endswith(url_end)
    if situation in REFUSALS:
        assert REFUSALS[situation] in body
    expected_targets = danger_targets if role == 'manager' else set()
    assert _danger_zone_targets(body) == expected_targets


# situations before the start show the checklist "Setup"
CHECKLIST_SITUATIONS = {
    'draft',
    'registration_without_stage',
    'registration_not_startable',
    'registration_startable',
    'registration_deadline_passed',
    'checkin_before_start',
}


@pytest.mark.parametrize('role', ROLES)
@pytest.mark.parametrize('situation', SITUATIONS)
def test_overview_shows_the_checklist_before_the_start(
    clients, tourneys, situation, role
):
    body = _html(clients[role], tourneys[situation].url)

    if situation not in CHECKLIST_SITUATIONS:
        assert 'tournament-admin-setup-checklist' not in body
        return

    checklist = _section(body, 'tournament-admin-setup-checklist', '</table>')
    for label in ('Basisdaten', 'Struktur', 'Regeln', 'Check-in', 'Preise'):
        assert f'<th scope="row">{label}</th>' in checklist
    link_label = 'Ändern' if role == 'manager' else 'Anzeigen'
    assert f'>{link_label}</a>' in checklist
    assert '?tab=settings#general' in checklist
    structure_state = (
        'offen' if situation == 'registration_without_stage' else 'erledigt'
    )
    structure = _section(checklist, 'Struktur', '</tr>')
    assert f'>{structure_state}</span>' in structure
    # the tiles of the settings are gone from the overview
    assert 'tournament-overview-logo-card' not in body


@pytest.mark.parametrize('role', ROLES)
@pytest.mark.parametrize('situation', SITUATIONS)
def test_other_tabs_show_the_bar_but_no_next_step(
    clients, tourneys, situation, role
):
    body = _html(clients[role], tourneys[situation].url + '?tab=participants')

    assert _current_step(body) == SITUATIONS[situation][0]
    assert 'tournament-admin-next-step' not in body
    if SITUATIONS[situation][0] is None:
        assert '>Abgesagt</span>' in body


@pytest.mark.parametrize('role', ROLES)
def test_tournament_list_shows_the_steps(clients, tourneys, role):
    party = next(iter(tourneys.values())).party
    list_url = next(iter(tourneys.values())).url.rsplit('/tournaments/', 1)[0]
    body = _html(clients[role], list_url)
    assert str(party.id) in list_url

    for situation, tourney in tourneys.items():
        row = _section(body, tourney.tournament.title, '</tr>')
        label = LIST_LABELS[SITUATIONS[situation][0]]
        assert re.search(rf'<span class="tag[^"]*">{label}</span>', row), (
            situation
        )
