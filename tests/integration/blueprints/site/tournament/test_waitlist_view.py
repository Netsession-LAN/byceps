"""
The tournament page shows the waiting list: the note that a
registration goes on it, the own place, and who is waiting. Switched
off, a full tournament shows none of it.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from tests.helpers import http_client, log_in_user
from tests.integration.services.tournament.waitlist_helpers import (
    make_players,
    make_waitlist_tournament,
    register,
)


def _page(site_app, tournament, user) -> str:
    url = f'http://www.acmecon.test/tournaments/{tournament.slug}'
    log_in_user(user.id)
    with http_client(site_app, user_id=user.id) as client:
        return client.get(url).text


@pytest.mark.parametrize('enabled', [True, False])
def test_a_full_tournament(
    site_app, party, admin_user, make_user, make_ticket_category, enabled
):
    players = make_players(party, make_user, make_ticket_category, 4)
    tournament, _ = make_waitlist_tournament(party, admin_user, enabled=enabled)
    for player in players[: 3 if enabled else 2]:
        register(party, tournament, player)

    register_form = f'action="/tournaments/{tournament.slug}/register"'
    waiting_page = _page(site_app, tournament, players[2])
    newcomer_page = _page(site_app, tournament, players[3])

    if enabled:
        assert 'data-waitlist-place' in waiting_page
        assert 'nicht für dieses Turnier angemeldet' not in waiting_page
        assert 'data-waitlist>' in waiting_page
        assert players[2].screen_name in waiting_page
        assert 'data-waitlist-note' in newcomer_page
        assert register_form in newcomer_page
    else:
        assert 'data-waitlist' not in newcomer_page
        assert register_form not in newcomer_page
