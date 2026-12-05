"""
Referees: users with `tournament.admin` who are assigned to a
tournament as its admins handle its matches and participants.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

import pytest

from byceps.database import db
from byceps.services.tournament import (
    double_grand_final,
    tournament_admin_service,
)
from byceps.services.tournament.flatout2 import (
    FLATOUT2_TRACK_CHOICES_BY_MODE,
    FLATOUT2_VEHICLE_CHOICES_BY_MODE,
)
from byceps.services.tournament.models import (
    MatchState,
    ParticipantStatus,
    RegistrationMode,
    StageType,
    TournamentMode,
)

from tests.helpers import log_in_user
from tests.integration.blueprints.admin.tournament.page_fixtures import (
    make_solo_team,
)


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']


REFEREE_PERMISSIONS = {'admin.access', 'tournament.view', 'tournament.admin'}

# The routes referees may use, with a match and a participant of the
# tournament filled in.
REFEREE_ACTIONS = [
    'matches/{match_id}/result',
    'matches/{match_id}/result/delete',
    'matches/{match_id}/walkover',
    'matches/{match_id}/reschedule',
    'matches/{match_id}/dispute',
    'matches/{match_id}/host',
    'participants/{participant_id}/checkin',
    'participants/{participant_id}/status',
    'participants/{participant_id}/disqualify',
]

# Routes that stay with `tournament.manage`.
MANAGER_ONLY_ACTIONS = [
    'publish',
    'participants/{participant_id}/remove',
    'matches/{match_id}/slots/1',
]

# Valid form data of the actions on a match without a result.
OPEN_MATCH_ACTION_DATA = {
    'result': {'slot_1_points': '1', 'slot_2_points': '0'},
    'walkover': {'winner_slot': '1', 'comment': 'No show'},
    'reschedule': {'scheduled_at': '2026-12-05T20:15', 'comment': 'Down'},
    'dispute': {'reason_code': 'score_conflict', 'comment': 'Lag'},
}


def _post(client, url, data=None):
    response = client.post(url, data=data or {})
    assert response.status_code == 302
    return response


def _result(match):
    db.session.expire_all()
    return double_grand_final.get_match_results({match.id}).get(match.id)


def _assign_referees(tourney, manager, *users):
    tournament_admin_service.set_tournament_admin_user_ids(
        tourney.party.id,
        tourney.tournament.id,
        {user.id for user in users},
        manager,
    ).unwrap()


def _action_url(tourney, action):
    match = tourney.matches()[0]
    participant = tourney.participant_of(tourney.players[0])
    path = action.format(match_id=match.id, participant_id=participant.id)
    return f'{tourney.url}/{path}'


@pytest.fixture(scope='module')
def referee(make_admin):
    user = make_admin(REFEREE_PERMISSIONS)
    log_in_user(user.id)
    return user


@pytest.fixture(scope='module')
def referee_client(make_client, page_app, referee):
    return make_client(page_app, user_id=referee.id)


@pytest.fixture(scope='module')
def outsider_client(make_client, page_app, make_admin):
    """A referee who is not assigned to the tournament at hand."""
    outsider = make_admin(REFEREE_PERMISSIONS)
    log_in_user(outsider.id)
    return make_client(page_app, user_id=outsider.id)


@pytest.fixture
def make_refereed_tourney(page_make_tourney, page_manager, referee):
    def _wrapper(**kwargs):
        tourney = page_make_tourney(**kwargs)
        _assign_referees(tourney, page_manager, referee)
        return tourney

    return _wrapper


@pytest.fixture(scope='module')
def refereed_tourney(page_make_tourney, page_manager, referee):
    tourney = page_make_tourney(count=4)
    _assign_referees(tourney, page_manager, referee)
    return tourney


def test_referee_reports_corrects_and_deletes_a_result(
    referee_client, page_assert_flash, make_refereed_tourney
):
    tourney = make_refereed_tourney(count=2)
    (match,) = tourney.matches()
    url = tourney.url + f'/matches/{match.id}'

    _post(
        referee_client,
        url + '/result',
        {'slot_1_points': '1', 'slot_2_points': '0'},
    )
    page_assert_flash(referee_client, 'success', 'Ergebnis wurde gespeichert.')
    assert _result(match).winner_slot == 1

    _post(
        referee_client,
        url + '/result',
        {'slot_1_points': '0', 'slot_2_points': '1', 'comment': 'Typo'},
    )
    page_assert_flash(referee_client, 'success', 'Ergebnis wurde gespeichert.')
    assert _result(match).winner_slot == 2

    _post(referee_client, url + '/result/delete')
    page_assert_flash(referee_client, 'success', 'Ergebnis wurde gelöscht.')
    assert _result(match) is None


def test_referee_sets_a_walkover(
    referee_client, page_assert_flash, make_refereed_tourney
):
    tourney = make_refereed_tourney(count=2)
    (match,) = tourney.matches()

    _post(
        referee_client,
        tourney.url + f'/matches/{match.id}/walkover',
        {'winner_slot': '1', 'comment': 'No show'},
    )

    page_assert_flash(
        referee_client, 'success', 'Kampfloser Sieg wurde gespeichert.'
    )
    assert _result(match).score == {'walkover': True}


def test_referee_reschedules_and_opens_a_dispute(
    referee_client, page_assert_flash, make_refereed_tourney
):
    tourney = make_refereed_tourney(count=2)
    (match,) = tourney.matches()
    url = tourney.url + f'/matches/{match.id}'

    _post(
        referee_client,
        url + '/reschedule',
        {'scheduled_at': '2026-12-05T20:15', 'comment': 'Server down'},
    )
    page_assert_flash(referee_client, 'success', 'Match wurde neu angesetzt.')

    _post(
        referee_client,
        url + '/dispute',
        {'reason_code': 'score_conflict', 'comment': 'Lag'},
    )
    page_assert_flash(referee_client, 'success', 'Klärung wurde eröffnet.')
    assert tourney.match(match.id).state == MatchState.disputed


def _flatout2_generation_data(participants):
    data = {
        'round_starts_at_round_1': '',
        'flatout2_match_count_round_1': '1',
        'flatout2_race_count_round_1': '1',
        'flatout2_mode_round_1_race_1': 'single_race',
        'flatout2_track_round_1_race_1': (
            FLATOUT2_TRACK_CHOICES_BY_MODE['single_race'][0]
        ),
        'flatout2_vehicle_round_1_race_1': (
            FLATOUT2_VEHICLE_CHOICES_BY_MODE['single_race'][0]
        ),
    }
    for slot_no, participant in enumerate(participants, start=1):
        key = f'flatout2_participant_round_1_match_1_slot_{slot_no}'
        data[key] = str(participant.id)
    return data


def test_referee_sets_the_host_of_a_flatout2_match(
    referee_client, page_client, page_assert_flash, make_refereed_tourney
):
    tourney = make_refereed_tourney(
        stage_type=StageType.ffa_flatout2_single_elimination,
        count=3,
        mode=TournamentMode.ffa,
        settings={'max_players_per_match': 8},
        generate=False,
    )
    _post(
        page_client,
        tourney.url + f'/stages/{tourney.stage.id}/generate',
        _flatout2_generation_data(tourney.participants()),
    )
    (match,) = tourney.matches()
    host = tourney.participant_of(tourney.players[1])
    url = tourney.url + f'/matches/{match.id}'

    page = referee_client.get(url).get_data(as_text=True)
    assert f'/matches/{match.id}/host' in page

    _post(referee_client, url + '/host', {'host_participant_id': str(host.id)})

    page_assert_flash(
        referee_client, 'success', 'FlatOut-2-Host wurde aktualisiert.'
    )
    assert tourney.match(match.id).settings['host_participant_id'] == str(
        host.id
    )


def test_referee_checks_a_participant_in(
    referee_client, page_assert_flash, make_refereed_tourney
):
    now = datetime.utcnow()
    tourney = make_refereed_tourney(
        count=2,
        publish=False,
        generate=False,
        checkin_open_at=now - timedelta(hours=1),
        checkin_close_at=now + timedelta(hours=1),
    )
    participant = tourney.participant_of(tourney.players[0])

    _post(
        referee_client,
        tourney.url + f'/participants/{participant.id}/checkin',
        {'checked_in': '1'},
    )

    page_assert_flash(
        referee_client, 'success', f'{participant.name} ist eingecheckt.'
    )


def test_referee_sets_the_status_of_a_participant(
    referee_client, page_assert_flash, make_refereed_tourney
):
    tourney = make_refereed_tourney(
        count=1,
        publish=False,
        generate=False,
        registration_mode=RegistrationMode.team,
        team_size=1,
        substitute_count=0,
    )
    team = make_solo_team(tourney, tourney.players[0])

    _post(
        referee_client,
        tourney.url + f'/participants/{team.id}/status',
        {'status': 'locked'},
    )

    page_assert_flash(
        referee_client, 'success', 'Status des Teilnehmers wurde gespeichert.'
    )
    (stored,) = tourney.participants()
    assert stored.status == ParticipantStatus.locked


def test_referee_disqualifies_a_participant(
    referee_client, page_assert_flash, make_refereed_tourney
):
    tourney = make_refereed_tourney(count=4)
    victim = tourney.participant_of(tourney.players[0])

    _post(
        referee_client,
        tourney.url + f'/participants/{victim.id}/disqualify',
        {'reason_code': 'admin_disqualification', 'comment': 'Cheating'},
    )

    page_assert_flash(
        referee_client, 'success', 'Teilnehmer wurde disqualifiziert.'
    )
    assert victim.id not in {p.id for p in tourney.participants()}


@pytest.mark.parametrize('action', REFEREE_ACTIONS)
def test_referee_of_another_tournament_is_forbidden(
    outsider_client, refereed_tourney, action
):
    url = _action_url(refereed_tourney, action)

    assert outsider_client.post(url, data={}).status_code == 403


def test_referee_cannot_reach_matches_of_another_tournament(
    referee_client, page_client, refereed_tourney, page_make_tourney
):
    """The tournament in the URL is the referee's own, the match is not."""
    foreign = page_make_tourney(count=2)
    (match,) = foreign.matches()
    url = refereed_tourney.url + f'/matches/{match.id}'
    participant = foreign.participants()[0]

    for action, data in OPEN_MATCH_ACTION_DATA.items():
        _post(referee_client, f'{url}/{action}', data)
    _post(
        referee_client,
        url + '/host',
        {'host_participant_id': str(participant.id)},
    )

    assert _result(match) is None
    assert foreign.match(match.id) == match

    _post(
        page_client,
        foreign.url + f'/matches/{match.id}/result',
        {'slot_1_points': '1', 'slot_2_points': '0'},
    )
    _post(referee_client, url + '/result/delete')

    assert _result(match).winner_slot == 1


def test_referee_cannot_reach_participants_of_another_tournament(
    referee_client, refereed_tourney, page_make_tourney
):
    """The tournament in the URL is the referee's own, the participant
    is not.
    """
    now = datetime.utcnow()
    foreign = page_make_tourney(
        count=2,
        publish=False,
        generate=False,
        checkin_open_at=now - timedelta(hours=1),
        checkin_close_at=now + timedelta(hours=1),
    )
    player = foreign.players[0]
    participant = foreign.participant_of(player)
    url = refereed_tourney.url + f'/participants/{participant.id}'

    _post(referee_client, url + '/checkin', {'checked_in': '1'})
    _post(referee_client, url + '/status', {'status': 'locked'})
    _post(
        referee_client,
        url + '/disqualify',
        {'reason_code': 'admin_disqualification', 'comment': 'Cheating'},
    )

    assert foreign.participant_of(player) == participant


@pytest.mark.parametrize('action', MANAGER_ONLY_ACTIONS)
def test_referee_cannot_use_routes_of_managers(
    referee_client, refereed_tourney, action
):
    url = _action_url(refereed_tourney, action)

    assert referee_client.post(url, data={}).status_code == 403


@pytest.mark.parametrize('action', REFEREE_ACTIONS)
def test_manager_referees_every_tournament(
    page_client, page_make_tourney, action
):
    tourney = page_make_tourney(count=4)

    assert (
        page_client.post(_action_url(tourney, action), data={}).status_code
        == 302
    )


def test_match_page_offers_the_result_form_to_referees_only(
    referee_client, outsider_client, refereed_tourney
):
    match = refereed_tourney.matches()[0]
    url = refereed_tourney.url + f'/matches/{match.id}'

    referee_page = referee_client.get(url).get_data(as_text=True)
    outsider_page = outsider_client.get(url).get_data(as_text=True)

    assert f'/matches/{match.id}/result' in referee_page
    assert f'/matches/{match.id}/dispute' in referee_page
    assert f'/matches/{match.id}/slots/' not in referee_page
    assert f'/matches/{match.id}/result' not in outsider_page


def test_participant_page_offers_disqualification_but_not_removal(
    referee_client, outsider_client, refereed_tourney
):
    participant = refereed_tourney.participant_of(refereed_tourney.players[1])
    url = refereed_tourney.url + f'/participants/{participant.id}'

    referee_page = referee_client.get(url).get_data(as_text=True)
    outsider_page = outsider_client.get(url).get_data(as_text=True)

    assert f'/participants/{participant.id}/disqualify' in referee_page
    # a player has no status to set
    assert f'/participants/{participant.id}/status' not in referee_page
    assert f'/participants/{participant.id}/remove' not in referee_page
    assert f'/participants/{participant.id}/disqualify' not in outsider_page
