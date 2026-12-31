"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.extensions import load_extensions

from .service_test_helpers import _assign_party_ticket_to_user

from tests.helpers import generate_token


@pytest.fixture(scope='session', autouse=True)
def tournament_extensions_loaded():
    """Load the extensions before a test swaps a hook list, so that they
    register with the real lists and not with a test's stand-in."""
    load_extensions()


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
