"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime
from types import SimpleNamespace

import pytest

from byceps.services.tournament.roster_lock import is_roster_locked


NOW = datetime(2026, 12, 5, 18, 0)


@pytest.mark.parametrize(
    ('roster_lock_at', 'expected'),
    [
        (None, False),
        (datetime(2026, 12, 5, 18, 1), False),
        (datetime(2026, 12, 5, 18, 0), True),
        (datetime(2026, 12, 5, 17, 59), True),
    ],
)
def test_is_roster_locked(roster_lock_at, expected):
    tournament = SimpleNamespace(roster_lock_at=roster_lock_at)

    assert is_roster_locked(tournament, NOW) == expected
