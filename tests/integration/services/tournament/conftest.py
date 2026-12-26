"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from .service_test_helpers import _assign_party_ticket_to_user

from tests.helpers import generate_token


@pytest.fixture
def isolated_party(make_party, brand):
    """A party of its own, as the session-wide `party` fixture accumulates
    tournament categories from other tests."""
    return make_party(brand)


@pytest.fixture
def make_ticketed_user(party, make_user, make_ticket_category):
    """Return a factory for users that hold a ticket for `party`."""

    def _make_ticketed_user(screen_name_prefix):
        ticketed_user = make_user(screen_name_prefix + generate_token())
        _assign_party_ticket_to_user(
            party.id, ticketed_user, make_ticket_category
        )
        return ticketed_user

    return _make_ticketed_user
