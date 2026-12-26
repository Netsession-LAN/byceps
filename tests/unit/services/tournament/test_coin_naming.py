"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime

from flask_babel import force_locale
import pytest

from byceps.services.party.models import PartyID
from byceps.services.tournament.coin_naming import (
    format_coin_amount,
    get_coin_name,
    get_coin_name_arguments,
    normalize_coin_names,
)
from byceps.services.tournament.models import CoinSettings


def _settings(
    singular: str | None = None, plural: str | None = None
) -> CoinSettings:
    now = datetime(2026, 12, 11, 12, 0)
    return CoinSettings(
        party_id=PartyID('coin-naming-party'),
        enabled=True,
        default_coin_amount=1,
        created_at=now,
        updated_at=now,
        coin_name_singular=singular,
        coin_name_plural=plural,
    )


@pytest.mark.parametrize(
    ('count', 'expected'), [(0, 'coins'), (1, 'coin'), (3, 'coins')]
)
def test_without_name_of_its_own_coins_keep_their_default_name(count, expected):
    assert get_coin_name(_settings(), count) == expected


@pytest.mark.parametrize(('count', 'expected'), [(1, 'Coin'), (2, 'Coins')])
def test_default_name_is_translated(count, expected):
    with force_locale('de'):
        assert get_coin_name(_settings(), count) == expected


@pytest.mark.parametrize(
    ('count', 'expected'), [(0, 'Lose'), (1, 'Los'), (5, 'Lose')]
)
@pytest.mark.parametrize('locale', ['en', 'de'])
def test_name_of_its_own_is_used_in_every_language(count, expected, locale):
    with force_locale(locale):
        assert get_coin_name(_settings('Los', 'Lose'), count) == expected


def test_incomplete_name_of_its_own_falls_back_to_default():
    assert get_coin_name(_settings('Los', None), 2) == 'coins'


def test_format_coin_amount():
    assert format_coin_amount(_settings(), 1) == '1 coin'
    assert format_coin_amount(_settings('Los', 'Lose'), 3) == '3 Lose'


def test_name_arguments_with_default_name():
    assert get_coin_name_arguments(_settings()) == {
        'coin': 'coin',
        'coins': 'coins',
        'coin_title': 'Coin',
        'coins_title': 'Coins',
    }


def test_name_arguments_keep_a_name_of_its_own_as_entered():
    assert get_coin_name_arguments(_settings('token', 'tokens')) == {
        'coin': 'token',
        'coins': 'tokens',
        'coin_title': 'Token',
        'coins_title': 'Tokens',
    }


@pytest.mark.parametrize(
    ('singular', 'plural', 'expected'),
    [
        (None, None, (None, None)),
        (' ', '', (None, None)),
        (' Los ', 'Lose', ('Los', 'Lose')),
    ],
)
def test_normalize_coin_names(singular, plural, expected):
    assert normalize_coin_names(singular, plural).unwrap() == expected


@pytest.mark.parametrize(('singular', 'plural'), [('Los', ''), (None, 'Lose')])
def test_normalize_coin_names_needs_both_or_neither(singular, plural):
    result = normalize_coin_names(singular, plural)

    assert result.unwrap_err() == (
        'Please enter the name in singular and plural, or leave both empty.'
    )
