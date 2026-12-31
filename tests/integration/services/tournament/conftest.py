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


# Combination matrices: all combinations carry the first marker, the
# ones that run by default also the second. The others only run when
# the first marker is selected (`-m tournament_matrix`).
MATRIX_MARKER = 'tournament_matrix'
MATRIX_SHORT_MARKER = 'tournament_matrix_short'


def pytest_configure(config):
    config.addinivalue_line(
        'markers', f'{MATRIX_MARKER}: a combination of a tournament matrix'
    )
    config.addinivalue_line(
        'markers',
        f'{MATRIX_SHORT_MARKER}: a combination that runs by default',
    )


def pytest_collection_modifyitems(config, items):
    if MATRIX_MARKER in (config.getoption('markexpr') or ''):
        return

    selected, deselected = [], []
    for item in items:
        if _is_left_out_by_default(item):
            deselected.append(item)
        else:
            selected.append(item)
    if deselected:
        config.hook.pytest_deselected(items=deselected)
        items[:] = selected


def _is_left_out_by_default(item) -> bool:
    return (
        item.get_closest_marker(MATRIX_MARKER) is not None
        and item.get_closest_marker(MATRIX_SHORT_MARKER) is None
    )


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
