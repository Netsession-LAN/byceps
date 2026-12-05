"""
The match page says whom a waiting match waits for: the opponent only
when exactly one participant is set.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament.models import StageType

from tests.helpers import generate_token, http_client
from tests.integration.services.tournament.service_test_helpers import (
    _admin_report,
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _matches_with_slots,
    _publish,
    _register_with_tickets,
)


BASE_URL = 'http://www.acmecon.test/tournaments'


def _final_page(site_app, tournament, final) -> str:
    with http_client(site_app) as client:
        response = client.get(
            f'{BASE_URL}/{tournament.slug}/matches/{final.id}'
        )
    assert response.status_code == 200
    return response.get_data(as_text=True)


def test_the_final_waits_for_participants_then_for_the_opponent(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _create_solo_duel(
        party.id,
        admin_user,
        'tournament-waiting-',
        'Waiting Cup ' + generate_token(),
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Bracket',
        {'include_consolation_final': False},
    )
    _register_with_tickets(
        party.id,
        tournament.id,
        _make_users(make_user, 'Waiting_', 4),
        make_ticket_category,
    )
    _publish(party.id, tournament.id, admin_user)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)
    matches, _ = _matches_with_slots(party.id, tournament.id)
    final = next(m for m in matches if m.state.value == 'pending')
    semi_final = next(m for m in matches if m.state.value == 'ready')

    html = _final_page(site_app, tournament, final)
    assert 'Wartet auf Teilnehmer' in html
    assert 'Wartet auf Gegner' not in html

    assert _admin_report(
        party.id, tournament.id, semi_final, admin_user, 1, generate_token()
    ).is_ok()
    html = _final_page(site_app, tournament, final)
    assert 'Wartet auf Gegner' in html
    assert 'Wartet auf Teilnehmer' not in html
