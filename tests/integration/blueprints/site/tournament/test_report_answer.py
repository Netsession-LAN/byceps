"""
The opponent sees a reported result that waits for the confirmation
on the match page, and confirms it there.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta
import re

from byceps.database import db
from byceps.services.ticketing import (
    ticket_creation_service,
    ticket_user_management_service,
)
from byceps.services.tournament import (
    match_generation,
    registration_service,
    result_takeover,
    stage_service,
    tournament_lifecycle_service,
    tournament_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentStage,
)
from byceps.services.tournament.models import (
    MatchState,
    RegistrationMode,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token, http_client, log_in_user


VERSION_PATTERN = re.compile(r'name="lock_version" value="(\d+)"')


def _live_duel(party, admin_user, make_user, make_ticket_category):
    tournament = tournament_service.create_tournament(
        party.id,
        'tournament-answer-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Answer',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()
    stage = stage_service.create_stage(
        party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination,
            name='SE',
            settings={'include_consolation_final': False},
        ),
        admin_user,
    ).unwrap()
    players = []
    for _ in range(2):
        player = make_user('NS_Answer_' + generate_token())
        category = make_ticket_category(
            party.id, 'NS-Ticket-' + generate_token()
        )
        ticket = ticket_creation_service.create_ticket(category, player)
        ticket_user_management_service.appoint_user(ticket.id, player, player)
        assert registration_service.register_user(
            party.id, tournament.id, player
        ).is_ok()
        players.append(player)
    assert tournament_lifecycle_service.publish_tournament(
        party.id, tournament.id, admin_user
    ).is_ok()
    match = match_generation.generate_stage_matches(
        party.id, tournament.id, stage.id, admin_user
    ).unwrap()[0]

    for player in players:
        log_in_user(player.id)
    return tournament, match, players


def test_the_opponent_confirms_a_reported_result(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament, match, players = _live_duel(
        party, admin_user, make_user, make_ticket_category
    )
    match_url = (
        f'http://www.acmecon.test/tournaments/{tournament.slug}'
        f'/matches/{match.id}'
    )
    with http_client(site_app, user_id=players[0].id) as client:
        form = {
            'slot_1_points': '2',
            'slot_2_points': '1',
            'idempotency_key': generate_token(),
        }
        assert client.post(match_url + '/report', data=form).status_code == 302

    with http_client(site_app, user_id=players[1].id) as client:
        page = client.get(match_url)
        assert page.status_code == 200
        assert 'Ergebnis bestätigen' in page.text
        version = VERSION_PATTERN.search(page.text).group(1)

        response = client.post(
            match_url + '/report/confirm', data={'lock_version': version}
        )
        assert response.status_code == 302

    db.session.expire_all()
    db_match = db.session.get(DbTournamentMatch, match.id)
    assert db_match.state == MatchState.completed.value


def test_contradicting_reports_and_the_decision_on_the_page(
    site_app, party, admin_user, make_user, make_ticket_category
):
    """Both reports are shown, the admin decides as the
    tournament admins."""
    tournament, match, players = _live_duel(
        party, admin_user, make_user, make_ticket_category
    )
    match_url = (
        f'http://www.acmecon.test/tournaments/{tournament.slug}'
        f'/matches/{match.id}'
    )
    for player, points in zip(players, [('2', '1'), ('0', '2')], strict=True):
        with http_client(site_app, user_id=player.id) as client:
            form = {
                'slot_1_points': points[0],
                'slot_2_points': points[1],
                'idempotency_key': generate_token(),
            }
            response = client.post(match_url + '/report', data=form)
            assert response.status_code == 302

    with http_client(site_app, user_id=players[0].id) as client:
        page = client.get(match_url)
    assert 'Die Meldungen widersprechen sich' in page.text

    first = result_takeover.get_open_reports(match.id)[0]
    assert result_takeover.accept_reported_result(
        party.id, tournament.id, match.id, admin_user, first.id
    ).is_ok()

    with http_client(site_app, user_id=players[1].id) as client:
        page = client.get(match_url)
    assert 'von der Turnierleitung' in page.text
    assert admin_user.screen_name not in page.text


def test_the_page_says_who_reports_and_what_a_match_waits_for(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament, match, players = _live_duel(
        party, admin_user, make_user, make_ticket_category
    )
    db_stage = db.session.get(DbTournamentStage, match.stage_id)
    db_stage.settings_json = {
        **(db_stage.settings_json or {}),
        'result_report_mode': 'admin_only',
    }
    db.session.commit()
    match_url = (
        f'http://www.acmecon.test/tournaments/{tournament.slug}'
        f'/matches/{match.id}'
    )

    with http_client(site_app, user_id=players[0].id) as client:
        page = client.get(match_url)
    assert 'Ergebnisse trägt die Turnierleitung ein.' in page.text

    assert tournament_lifecycle_service.unpublish_tournament(
        party.id, tournament.id, admin_user
    ).is_ok()
    with http_client(site_app, user_id=players[0].id) as client:
        page = client.get(match_url)
    assert 'Turnier noch nicht gestartet' in page.text


def test_the_opponent_may_still_answer_after_the_deadline(
    site_app, party, admin_user, make_user, make_ticket_category
):
    """The timer has not run yet."""
    tournament, match, players = _live_duel(
        party, admin_user, make_user, make_ticket_category
    )
    match_url = (
        f'http://www.acmecon.test/tournaments/{tournament.slug}'
        f'/matches/{match.id}'
    )
    with http_client(site_app, user_id=players[0].id) as client:
        form = {
            'slot_1_points': '2',
            'slot_2_points': '1',
            'idempotency_key': generate_token(),
        }
        assert client.post(match_url + '/report', data=form).status_code == 302
    db_match = db.session.get(DbTournamentMatch, match.id)
    db_match.confirmation_deadline_at = datetime.utcnow() - timedelta(minutes=1)
    db.session.commit()

    with http_client(site_app, user_id=players[1].id) as client:
        page = client.get(match_url)

    assert (
        'Die Frist für die Bestätigung ist abgelaufen. Du kannst noch '
        'antworten, bis die Turnierleitung entscheidet.'
    ) in page.text


def test_a_participant_contests_a_completed_result(
    site_app, party, admin_user, make_user, make_ticket_category
):
    """Only if the stage allows it, and only the side that did not
    report the result."""
    tournament, match, players = _live_duel(
        party, admin_user, make_user, make_ticket_category
    )
    db_stage = db.session.get(DbTournamentStage, match.stage_id)
    db_stage.settings_json = {
        **(db_stage.settings_json or {}),
        'completed_result_contestable': True,
        'result_report_mode': 'winner_can_report',
    }
    db.session.commit()
    match_url = (
        f'http://www.acmecon.test/tournaments/{tournament.slug}'
        f'/matches/{match.id}'
    )
    for player in players:
        with http_client(site_app, user_id=player.id) as client:
            form = {
                'slot_1_points': '2',
                'slot_2_points': '1',
                'idempotency_key': generate_token(),
            }
            client.post(match_url + '/report', data=form)

    contesting = []
    for player in players:
        with http_client(site_app, user_id=player.id) as client:
            if 'contest-completed-reason' in client.get(match_url).text:
                contesting.append(player)
    assert len(contesting) == 1

    with http_client(site_app, user_id=contesting[0].id) as client:
        response = client.post(
            match_url + '/result/contest', data={'reason': 'Wrong.'}
        )
        assert response.status_code == 302

    db.session.expire_all()
    db_match = db.session.get(DbTournamentMatch, match.id)
    assert db_match.state == MatchState.disputed.value
