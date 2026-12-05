"""
Taking part needs no permission: a user without any permission of the
tournament system registers and reports a result.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import re

from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament import tournament_queries
from byceps.services.tournament.dbmodels import (
    DbTournamentResultReportReceipt,
)
from byceps.services.tournament.models import StageType
from byceps.util.authz import get_permissions_for_user

from tests.helpers import http_client, log_in_user
from tests.integration.services.tournament.service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _give_tickets,
    _make_users,
    _publish,
)


BASE_URL = 'http://www.acmecon.test/tournaments'

KEY_PATTERN = re.compile(r'name="idempotency_key" value="([^"]+)"')


def _register(site_app, tournament, player) -> None:
    log_in_user(player.id)
    with http_client(site_app, user_id=player.id) as client:
        response = client.post(f'{BASE_URL}/{tournament.slug}/register')
    assert response.status_code == 302


def _report(site_app, match_url, player) -> None:
    with http_client(site_app, user_id=player.id) as client:
        page = client.get(match_url)
        found = KEY_PATTERN.search(page.text)
        assert found, 'the player is not offered the result form'
        response = client.post(
            match_url + '/report',
            data={
                'slot_1_points': '2',
                'slot_2_points': '1',
                'idempotency_key': found.group(1),
            },
        )
    assert response.status_code == 302


def test_user_without_permissions_registers_and_reports_a_result(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-no-permission-', 'No Permission Cup'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Bracket',
    )
    players = _make_users(make_user, 'NoPermission_', 2)
    _give_tickets(party.id, players, make_ticket_category)
    for player in players:
        assert not get_permissions_for_user(player.id)
        _register(site_app, tournament, player)

    participants = tournament_queries.get_participants_for_tournament(
        party.id, tournament.id
    )
    assert {p.user_id for p in participants} == {p.id for p in players}

    _publish(party.id, tournament.id, admin_user)
    match = _generate_matches(party.id, tournament.id, stage.id, admin_user)[0]
    _report(
        site_app, f'{BASE_URL}/{tournament.slug}/matches/{match.id}', players[0]
    )

    receipt_count = db.session.scalar(
        select(func.count())
        .select_from(DbTournamentResultReportReceipt)
        .filter_by(match_id=match.id)
    )
    assert receipt_count == 1
