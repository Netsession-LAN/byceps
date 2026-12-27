"""
The page of a started tournament that takes late registrations offers
to register and says until when. Switched off, it does not.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from tests.helpers import http_client, log_in_user
from tests.integration.services.tournament.late_registration_helpers import (
    end_checkin,
    make_late_registration_tournament,
    make_players,
)


def _page(site_app, tournament, user) -> str:
    url = f'http://www.acmecon.test/tournaments/{tournament.slug}'
    log_in_user(user.id)
    with http_client(site_app, user_id=user.id) as client:
        return client.get(url).text


@pytest.mark.parametrize('enabled', [True, False])
def test_a_started_tournament(
    site_app, party, admin_user, make_user, make_ticket_category, enabled
):
    players = make_players(party, make_user, make_ticket_category, 3)
    tournament, _ = make_late_registration_tournament(
        party, admin_user, players[:2], enabled=enabled
    )

    page = _page(site_app, tournament, players[2])

    register_form = f'action="/tournaments/{tournament.slug}/register"'
    if enabled:
        assert 'data-late-registration-note' in page
        assert register_form in page
    else:
        assert 'data-late-registration-note' not in page
        assert register_form not in page


def test_after_the_checkin_the_page_names_the_admins(
    site_app, party, admin_user, make_user, make_ticket_category
):
    players = make_players(party, make_user, make_ticket_category, 3)
    tournament, _ = make_late_registration_tournament(
        party, admin_user, players[:2]
    )
    end_checkin(tournament.id)

    page = _page(site_app, tournament, players[2])

    assert 'data-late-registration-note' in page
    assert 'Turnier-Admins' in page
    assert f'action="/tournaments/{tournament.slug}/register"' not in page
