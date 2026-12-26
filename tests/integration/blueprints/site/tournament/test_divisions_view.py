"""
The tournament page shows the division of the player, its check-in,
and all divisions.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

from byceps.services.tournament import tournament_lifecycle_service
from byceps.services.tournament.divisions import (
    division_assignment,
    division_checkin,
    division_service,
)
from byceps.services.tournament.divisions.models import DivisionFields

from tests.helpers import http_client, log_in_user
from tests.integration.services.tournament.division_helpers import (
    create_division_with_stage,
    create_tournament,
    register_players,
)


def test_the_player_sees_and_uses_the_checkin_of_their_division(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    now = datetime.utcnow()
    division, _ = create_division_with_stage(
        party,
        tournament,
        admin_user,
        'Friday Field',
        participant_limit=8,
        checkin_open_at=now - timedelta(minutes=5),
        checkin_close_at=now + timedelta(minutes=10),
    )
    division_service.create_division(
        party.id, tournament.id, DivisionFields(name='Sunday Field'), admin_user
    )
    players, participant_ids = register_players(
        party, tournament, make_user, make_ticket_category, 2
    )
    division_assignment.assign_participant(
        party.id,
        tournament.id,
        division_assignment.Assignment(
            participant_id=participant_ids[0], division_id=division.id
        ),
        admin_user,
    )
    assert tournament_lifecycle_service.publish_tournament(
        party.id, tournament.id, admin_user
    ).is_ok()

    url = f'http://www.acmecon.test/tournaments/{tournament.slug}'
    log_in_user(players[0].id)
    with http_client(site_app, user_id=players[0].id) as client:
        page = client.get(url).text
        checked_in = client.post(url + '/checkin')

    log_in_user(players[1].id)
    with http_client(site_app, user_id=players[1].id) as client:
        other_page = client.get(url).text

    assert 'Friday Field' in page
    assert 'Sunday Field' in page
    assert 'einchecken' in page
    assert checked_in.status_code == 302
    assert division_checkin.count_division_checkins(division.id) == (1, 1)
    assert 'einchecken' not in other_page
