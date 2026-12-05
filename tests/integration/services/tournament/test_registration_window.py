"""
A registration window policy of an extension decides whether users
enter or withdraw; without one, the registration of the tournament does.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import registration_service, registration_window
from byceps.services.tournament.registration_window import RegistrationAction
from byceps.util.result import Err

from .service_test_helpers import (
    _create_solo_duel,
    _give_tickets,
    _make_users,
)


def _closing_policy(tournament, action, now):
    if action == RegistrationAction.enter:
        return Err('Entering is closed by the policy.')
    return Err('Withdrawing is closed by the policy.')


@pytest.fixture
def closing_policy(monkeypatch):
    monkeypatch.setattr(registration_window, '_policies', [_closing_policy])


@pytest.fixture
def draft(party, admin_user, make_user, make_ticket_category):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-window-', 'NS Window'
    )
    users = _make_users(make_user, 'Window_', 1)
    _give_tickets(party.id, users, make_ticket_category)
    return tournament, users[0]


def test_policy_decides_about_entering_and_withdrawing(
    admin_app, monkeypatch, draft
):
    tournament, player = draft
    monkeypatch.setattr(registration_window, '_policies', [])
    assert registration_service.register_user(
        tournament.party_id, tournament.id, player
    ).is_ok()

    monkeypatch.setattr(registration_window, '_policies', [_closing_policy])

    withdrawal = registration_service.deregister_user(
        tournament.party_id, tournament.id, player
    )
    assert withdrawal.unwrap_err() == 'Withdrawing is closed by the policy.'


def test_policy_refuses_entering(admin_app, closing_policy, draft):
    tournament, player = draft

    entry = registration_service.register_user(
        tournament.party_id, tournament.id, player
    )

    assert entry.unwrap_err() == 'Entering is closed by the policy.'
