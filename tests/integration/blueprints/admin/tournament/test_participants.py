"""
Admin participant and team management.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from io import BytesIO
from uuid import uuid4

from PIL import Image
import pytest

from byceps.services.tournament import registration_validation
from byceps.services.tournament.models import (
    ParticipantStatus,
    RegistrationMode,
    TeamMemberRole,
)


from tests.integration.blueprints.admin.tournament.page_fixtures import (
    make_solo_team,
)


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']


def _post(client, url, data=None, **kwargs):
    response = client.post(url, data=data or {}, **kwargs)
    assert response.status_code == 302
    return response


@pytest.fixture(scope='module')
def draft(page_make_tourney):
    return page_make_tourney(count=3, publish=False, generate=False)


def test_add_participant(
    page_client, page_assert_flash, page_flashes, draft, page_make_players
):
    (newcomer,) = page_make_players(draft.party, 1)
    url = draft.url + '/participants/add'

    response = _post(page_client, url, {'screen_name': newcomer.screen_name})
    assert response.location.endswith('?tab=participants')
    page_assert_flash(page_client, 'success', 'Teilnehmer wurde hinzugefügt.')
    assert newcomer.id in {p.user_id for p in draft.participants()}

    # a second time
    _post(page_client, url, {'screen_name': newcomer.screen_name})
    (flash,) = page_flashes(page_client)
    assert flash[0] == 'danger'

    _post(page_client, url, {'screen_name': 'NoSuchUser' + str(uuid4())[:8]})
    page_assert_flash(page_client, 'danger', 'Unbekannter Benutzer.')

    _post(page_client, url, {'screen_name': 'ab'})
    page_assert_flash(page_client, 'danger', 'Ungültige Teilnehmerdaten.')


def test_set_seed(page_client, page_assert_flash, draft):
    participant = draft.participant_of(draft.players[0])
    url = draft.url + f'/participants/{participant.id}/seed'

    response = _post(
        page_client, url, {'seed': '1', 'return_to': 'participant'}
    )
    assert response.location.endswith(f'/participants/{participant.id}')
    page_assert_flash(page_client, 'success', 'Setzplatz wurde gespeichert.')
    assert draft.participant_of(draft.players[0]).seed == 1

    response = _post(page_client, url, {'seed': '99'})
    assert response.location.endswith('?tab=participants')
    page_assert_flash(
        page_client,
        'danger',
        'Der Setzplatz darf nicht größer sein als die Zahl der aktiven '
        'Teilnehmer.',
    )

    _post(page_client, url, {'seed': 'first'})
    page_assert_flash(page_client, 'danger', 'Ungültiger Setzplatz.')


def test_set_status(page_client, page_assert_flash, page_make_tourney):
    teams = page_make_tourney(
        count=1,
        publish=False,
        generate=False,
        registration_mode=RegistrationMode.team,
        team_size=1,
        substitute_count=0,
    )
    team = make_solo_team(teams, teams.players[0])
    url = teams.url + f'/participants/{team.id}/status'

    _post(page_client, url + '?return_to=participant', {'status': 'locked'})
    page_assert_flash(
        page_client, 'success', 'Status des Teilnehmers wurde gespeichert.'
    )
    (stored,) = teams.participants()
    assert stored.status == ParticipantStatus.locked

    _post(page_client, url, {'status': 'dropped'})
    page_assert_flash(page_client, 'danger', 'Ungültiger Status.')

    _post(
        page_client,
        teams.url + f'/participants/{uuid4()}/status',
        {'status': 'ready'},
    )
    page_assert_flash(page_client, 'danger', 'Unbekannter Teilnehmer.')


def test_a_player_has_no_status_to_set(page_client, page_assert_flash, draft):
    participant = draft.participant_of(draft.players[1])
    url = draft.url + f'/participants/{participant.id}/status'

    _post(page_client, url, {'status': 'locked'})

    page_assert_flash(
        page_client, 'danger', 'Nur bei Teams lässt sich der Status setzen.'
    )
    assert (
        draft.participant_of(draft.players[1]).status == ParticipantStatus.ready
    )


def test_disqualify_participant(
    page_client, page_assert_flash, page_make_tourney
):
    tourney = page_make_tourney(count=4)
    victim = tourney.participant_of(tourney.players[0])
    url = tourney.url + f'/participants/{victim.id}/disqualify'

    _post(page_client, url, {'reason_code': 'admin_disqualification'})
    page_assert_flash(
        page_client, 'danger', 'Ungültige Angaben zur Disqualifikation.'
    )

    _post(
        page_client,
        tourney.url + f'/participants/{uuid4()}/disqualify',
        {'reason_code': 'cheating', 'comment': 'Who?'},
    )
    page_assert_flash(page_client, 'danger', 'Unbekannter Teilnehmer.')

    response = _post(
        page_client,
        url,
        {
            'reason_code': 'admin_disqualification',
            'comment': 'Cheating',
            'return_to': 'participant',
        },
    )
    assert response.location.endswith(f'/participants/{victim.id}')
    page_assert_flash(
        page_client, 'success', 'Teilnehmer wurde disqualifiziert.'
    )
    assert victim.id not in {p.id for p in tourney.participants()}

    body = page_client.get(tourney.url + f'/participants/{victim.id}').get_data(
        as_text=True
    )
    assert victim.name in body


def test_remove_participant(page_client, page_assert_flash, draft):
    participant = draft.participant_of(draft.players[2])
    url = draft.url + f'/participants/{participant.id}/remove'

    _post(page_client, url, {'comment': '  '})
    page_assert_flash(page_client, 'danger', 'Bitte einen Kommentar angeben.')

    _post(page_client, url, {'comment': 'No ticket'})
    page_assert_flash(page_client, 'success', 'Teilnehmer wurde entfernt.')
    assert participant.id not in {p.id for p in draft.participants()}


@pytest.fixture(scope='module')
def team_tourney(page_make_tourney):
    return page_make_tourney(
        registration_mode=RegistrationMode.team,
        count=0,
        team_size=2,
        substitute_count=1,
        publish=False,
        generate=False,
    )


def _team(tourney, name):
    return next(p for p in tourney.participants() if p.name == name)


def _roles(team):
    members = registration_validation.get_team_members_for_participants(
        {team.id}
    ).get(team.id, [])
    return {member.user_id: member.role for member in members}


def _png() -> BytesIO:
    buffer = BytesIO()
    Image.new('RGB', (8, 8)).save(buffer, 'PNG')
    buffer.seek(0)
    return buffer


def test_create_team(
    page_client,
    page_assert_flash,
    page_flashes,
    team_tourney,
    page_make_players,
):
    captain, other = page_make_players(team_tourney.party, 2)
    url = team_tourney.url + '/teams/create'

    response = _post(
        page_client,
        url,
        {
            'name': 'Logo Lords',
            'captain_screen_name': captain.screen_name,
            'logo_file': (_png(), 'lords.png'),
        },
        content_type='multipart/form-data',
    )
    assert response.location.endswith('?tab=participants')
    page_assert_flash(page_client, 'success', 'Team wurde angelegt.')
    team = _team(team_tourney, 'Logo Lords')
    assert team.manager_user_id == captain.id
    assert team.logo_url
    assert _roles(team) == {captain.id: TeamMemberRole.captain}

    _post(page_client, url, {'name': 'Plain', 'captain_screen_name': 'x'})
    page_assert_flash(page_client, 'danger', 'Ungültige Teamdaten.')

    _post(
        page_client,
        url,
        {'name': 'Ghosts', 'captain_screen_name': 'Ghost' + str(uuid4())[:8]},
    )
    page_assert_flash(page_client, 'danger', 'Unbekannter Benutzer.')

    _post(
        page_client,
        url,
        {
            'name': 'Broken Logo',
            'captain_screen_name': other.screen_name,
            'logo_file': (BytesIO(b'not an image'), 'logo.png'),
        },
        content_type='multipart/form-data',
    )
    (flash,) = page_flashes(page_client)
    assert flash[0] == 'danger'
    assert 'Broken Logo' not in {p.name for p in team_tourney.participants()}

    # captain of another team already
    _post(
        page_client,
        url,
        {'name': 'Twice', 'captain_screen_name': captain.screen_name},
    )
    (flash,) = page_flashes(page_client)
    assert flash[0] == 'danger'


def test_team_members_and_captain(
    page_client, page_assert_flash, team_tourney, page_make_players
):
    captain, mate, sub = page_make_players(team_tourney.party, 3)
    _post(
        page_client,
        team_tourney.url + '/teams/create',
        {'name': 'Crew', 'captain_screen_name': captain.screen_name},
    )
    page_assert_flash(page_client, 'success', 'Team wurde angelegt.')
    team = _team(team_tourney, 'Crew')
    team_url = team_tourney.url + f'/teams/{team.id}'

    for member in (mate, sub):
        response = _post(
            page_client,
            team_url + '/members/add',
            {'screen_name': member.screen_name, 'return_to': 'participant'},
        )
        assert response.location.endswith(f'/participants/{team.id}')
        page_assert_flash(
            page_client, 'success', 'Teammitglied wurde hinzugefügt.'
        )
    assert set(_roles(team)) == {captain.id, mate.id, sub.id}

    _post(page_client, team_url + '/members/add', {'screen_name': 'zz'})
    page_assert_flash(
        page_client, 'danger', 'Ungültige Daten zum Teammitglied.'
    )
    _post(
        page_client,
        team_url + '/members/add',
        {'screen_name': 'Nobody' + str(uuid4())[:8]},
    )
    page_assert_flash(page_client, 'danger', 'Unbekannter Benutzer.')

    _post(
        page_client,
        team_tourney.url + f'/teams/{uuid4()}/members/add',
        {'screen_name': sub.screen_name},
    )
    page_assert_flash(page_client, 'danger', 'Unbekanntes Team.')

    _post(page_client, team_url + '/captain', {'member_user_id': 'captain'})
    page_assert_flash(page_client, 'danger', 'Ungültiges Team-Mitglied.')
    _post(page_client, team_url + '/captain', {'member_user_id': str(mate.id)})
    page_assert_flash(page_client, 'success', 'Teamkapitän wurde geändert.')
    assert _roles(team)[mate.id] == TeamMemberRole.captain
    _post(page_client, team_url + '/captain', {'member_user_id': str(uuid4())})
    page_assert_flash(page_client, 'danger', 'Unbekanntes Teammitglied.')

    _post(page_client, team_url + f'/members/{mate.id}/remove')
    page_assert_flash(
        page_client,
        'danger',
        'Der Captain kann nicht aus dem Team entfernt werden.',
    )
    _post(page_client, team_url + f'/members/{captain.id}/remove')
    page_assert_flash(page_client, 'success', 'Teammitglied wurde entfernt.')
    assert captain.id not in _roles(team)


@pytest.mark.parametrize(
    'path',
    [
        '/participants/add',
        '/participants/{random}/seed',
        '/participants/{random}/status',
        '/participants/{random}/disqualify',
        '/participants/{random}/remove',
        '/teams/create',
        '/teams/{random}/members/add',
        '/teams/{random}/members/{random}/remove',
        '/teams/{random}/captain',
    ],
)
def test_unknown_tournament_is_not_found(page_client, draft, path):
    url = (
        'http://admin.acmecon.test/tournaments'
        f'/for_party/{draft.party.id}/tournaments/{uuid4()}'
        + path.format(random=uuid4())
    )

    assert page_client.post(url, data={}).status_code == 404
