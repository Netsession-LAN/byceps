"""
The tournament page tells the players of a tournament with assigned
ticket categories that their ticket is their registration, instead of
offering to register or unregister. Other tournaments are unchanged.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from tests.helpers import http_client, log_in_user
from tests.integration.services.tournament.service_test_helpers import (
    _give_tickets,
)
from tests.integration.services.tournament.ticket_entry_helpers import (
    assign_category,
    create_category,
    create_tournament,
    issue_ticket,
    make_players,
    reconcile,
)


MESSAGE = 'Dein Ticket ist deine Anmeldung.'


def _page(site_app, user, tournament, path=''):
    url = f'http://www.acmecon.test/tournaments/{tournament.slug}{path}'
    log_in_user(user.id)
    with http_client(site_app, user_id=user.id) as client:
        return client.get(url).text


def test_the_ticket_is_the_registration(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    category = create_category(party, make_ticket_category)
    entered, other = make_players(make_user, 2)
    issue_ticket(category, entered)
    _give_tickets(party.id, [other], make_ticket_category)
    assign_category(party, tournament, category, admin_user)
    reconcile(party, tournament, admin_user)

    pages = [
        _page(site_app, entered, tournament),
        _page(site_app, other, tournament),
        _page(site_app, other, tournament, '/participants'),
    ]

    for page in pages:
        assert MESSAGE in page
        assert f'/tournaments/{tournament.slug}/register"' not in page
        assert f'/tournaments/{tournament.slug}/unregister"' not in page


def test_without_a_category_players_register_as_before(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    [player] = make_players(make_user, 1)
    _give_tickets(party.id, [player], make_ticket_category)

    page = _page(site_app, player, tournament)

    assert MESSAGE not in page
    assert f'/tournaments/{tournament.slug}/register"' in page
