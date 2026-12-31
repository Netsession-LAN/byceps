"""
Coins at the same time: a deregistration while the tournament is
canceled refunds once; an adjustment by an admin at the same
time as a charge or another adjustment cannot overdraw.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import (
    coin_service,
    registration_service,
    tournament_lifecycle_service,
)

from .race_helpers import count_ok, errors, run_at_once
from .service_test_helpers import (
    _assign_party_ticket_to_user,
    _coins,
    _create_solo_duel,
)

from tests.helpers import generate_token


START_COINS = 10
COST = 3


@pytest.fixture
def coin_party(admin_app, party, admin_user):
    assert coin_service.configure_coin_settings(
        party.id,
        admin_user,
        enabled=True,
        default_coin_amount=START_COINS,
        ticket_category_coin_amounts={},
    ).is_ok()
    return party


@pytest.fixture
def make_player(coin_party, make_user, make_ticket_category):
    def _make():
        user = make_user('NS_CoinRace_' + generate_token())
        _assign_party_ticket_to_user(coin_party.id, user, make_ticket_category)
        return user

    return _make


def _coin_duel(party, admin_user):
    return _create_solo_duel(
        party.id,
        admin_user,
        'tournament-coin-race-',
        'NS Coin Race',
        coin_cost=COST,
    )


def _adjust(party, user, amount, admin_user):
    return lambda: coin_service.adjust_user_coins(
        party.id, user.id, amount, 'Race', admin_user
    )


def test_a_deregistration_while_the_tournament_is_canceled(
    admin_app, coin_party, admin_user, make_player
):
    """The registration is refunded once, not twice."""
    tournament = _coin_duel(coin_party, admin_user)
    player = make_player()
    assert registration_service.register_user(
        coin_party.id, tournament.id, player
    ).is_ok()

    outcomes = run_at_once(
        admin_app,
        [
            lambda: registration_service.deregister_user(
                coin_party.id, tournament.id, player
            ),
            lambda: tournament_lifecycle_service.cancel_tournament(
                coin_party.id, tournament.id, admin_user
            ),
        ],
    )

    assert errors(outcomes) == []
    assert _coins(coin_party, player) == START_COINS


def test_two_adjustments_at_once(
    admin_app, coin_party, admin_user, make_player
):
    player = make_player()

    outcomes = run_at_once(
        admin_app,
        [
            _adjust(coin_party, player, -6, admin_user),
            _adjust(coin_party, player, -6, admin_user),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    assert _coins(coin_party, player) == START_COINS - 6


def test_an_adjustment_while_the_player_registers(
    admin_app, coin_party, admin_user, make_player
):
    tournament = _coin_duel(coin_party, admin_user)
    player = make_player()

    outcomes = run_at_once(
        admin_app,
        [
            _adjust(coin_party, player, -8, admin_user),
            lambda: registration_service.register_user(
                coin_party.id, tournament.id, player
            ),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    assert _coins(coin_party, player) >= 0
