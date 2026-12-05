"""
The participants tab says since when the rosters are locked.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime

import pytest


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']


LOCK_NOTICE = 'Kader gesperrt seit'


@pytest.mark.parametrize(
    ('roster_lock_at', 'is_locked'),
    [
        (None, False),
        (datetime(2999, 1, 1, 12, 0), False),
        (datetime(2026, 1, 1, 12, 0), True),
    ],
)
def test_participants_tab_shows_the_roster_lock(
    page_client, page_make_tourney, roster_lock_at, is_locked
):
    tourney = page_make_tourney(
        count=2, publish=False, generate=False, roster_lock_at=roster_lock_at
    )

    response = page_client.get(tourney.url + '?tab=participants')

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert (LOCK_NOTICE in body) == is_locked
    if is_locked:
        assert '01.01.2026, 13:00' in body
