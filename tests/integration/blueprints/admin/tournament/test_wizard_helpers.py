"""
Helpers of the stage builder wizard that the wizard pages only reach in
rare cases.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask import session
import pytest

from byceps.services.tournament.blueprints.admin.route_config import (
    STAGE_BUILDER_WIZARD_SESSION_KEY,
)
from byceps.services.tournament.blueprints.admin.wizard_helpers import (
    clear_stage_builder_wizard_state,
    get_stage_builder_wizard_state,
    set_stage_builder_wizard_state,
)


@pytest.fixture
def request_context(tourney_admin_app):
    with tourney_admin_app.test_request_context():
        yield


def test_stage_builder_state_is_kept_per_tournament(request_context):
    set_stage_builder_wizard_state('party-1', 'tournament-a', {'step': 'main'})
    set_stage_builder_wizard_state('party-1', 'tournament-b', {'step': 'x'})

    clear_stage_builder_wizard_state('party-1', 'tournament-b')

    assert get_stage_builder_wizard_state('party-1', 'tournament-a') == {
        'step': 'main'
    }
    assert get_stage_builder_wizard_state('party-1', 'tournament-b') == {}

    clear_stage_builder_wizard_state('party-1', 'tournament-a')

    assert session[STAGE_BUILDER_WIZARD_SESSION_KEY] == {}


@pytest.mark.parametrize(
    'stored_states',
    [
        {'party-1': 'garbage'},
        {'party-1': {'tournament-a': 'garbage'}},
    ],
)
def test_stage_builder_state_ignores_broken_session_data(
    request_context, stored_states
):
    session[STAGE_BUILDER_WIZARD_SESSION_KEY] = stored_states

    assert get_stage_builder_wizard_state('party-1', 'tournament-a') == {}
