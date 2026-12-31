"""
The name of the coins on the public tournament pages.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import coin_service, tournament_service
from byceps.services.tournament.models import (
    RegistrationMode,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token, http_client


BASE_URL = 'http://www.acmecon.test/tournaments'


@pytest.fixture
def coins_enabled(party, admin_user):
    before = coin_service.get_coin_settings(party.id)
    category_amounts = {
        item.ticket_category_id: item.coin_amount
        for item in coin_service.get_ticket_category_coin_settings_for_party(
            party.id
        )
    }
    _configure_coins(party, admin_user, True, category_amounts)

    yield

    _configure_coins(party, admin_user, before.enabled, category_amounts)
    coin_service.configure_coin_names(
        party.id, before.coin_name_singular, before.coin_name_plural
    ).unwrap()


def _configure_coins(party, admin_user, enabled, category_amounts) -> None:
    coin_service.configure_coin_settings(
        party.id,
        admin_user,
        enabled=enabled,
        default_coin_amount=0,
        ticket_category_coin_amounts=category_amounts,
    ).unwrap()


@pytest.fixture
def make_paid_tournament(party, admin_user):
    def _make(coin_cost: int):
        return tournament_service.create_tournament(
            party.id,
            'tournament-coin-names-' + generate_token().lower(),
            admin_user,
            TournamentFieldValues(
                title='Coin Name Cup',
                mode=TournamentMode.duel,
                registration_mode=RegistrationMode.solo,
                coin_cost=coin_cost,
            ),
        ).unwrap()

    return _make


def _get_texts(site_app, url: str) -> tuple[str, str]:
    with http_client(site_app) as client:
        english = client.get(url, headers={'Accept-Language': 'en'}).text
        german = client.get(url, headers={'Accept-Language': 'de'}).text
    return english, german


def test_without_name_of_its_own_coins_are_called_coins(
    site_app, coins_enabled, make_paid_tournament
):
    tournament = make_paid_tournament(3)

    english, german = _get_texts(site_app, f'{BASE_URL}/{tournament.slug}')
    english_index, german_index = _get_texts(site_app, f'{BASE_URL}/')

    assert '3 coins' in english
    assert '3 Coins' in german
    assert '<span>Coins</span>' in english_index
    assert '<span>Coins</span>' in german_index


def test_name_of_its_own_is_shown_in_singular_and_plural(
    site_app, party, coins_enabled, make_paid_tournament
):
    coin_service.configure_coin_names(party.id, 'Los', 'Lose').unwrap()
    one = make_paid_tournament(1)
    two = make_paid_tournament(2)

    one_english, one_german = _get_texts(site_app, f'{BASE_URL}/{one.slug}')
    two_english, two_german = _get_texts(site_app, f'{BASE_URL}/{two.slug}')
    english_index, german_index = _get_texts(site_app, f'{BASE_URL}/')

    assert '1 Los' in one_english
    assert '1 Los' in one_german
    assert '2 Lose' in two_english
    assert '2 Lose' in two_german
    assert '<span>Lose</span>' in english_index
    assert '<span>Lose</span>' in german_index
    assert '<span>Coins</span>' not in german_index
