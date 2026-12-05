"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament import coin_service


def test_configure_coin_names_creates_the_settings(isolated_party):
    settings = coin_service.configure_coin_names(
        isolated_party.id, 'Los', 'Lose'
    ).unwrap()

    assert not settings.enabled
    assert (settings.coin_name_singular, settings.coin_name_plural) == (
        'Los',
        'Lose',
    )
    assert coin_service.get_coin_name_arguments_for_party(isolated_party.id)[
        'coins'
    ] == ('Lose')


def test_configure_coin_names_with_empty_names_restores_the_default(
    isolated_party,
):
    coin_service.configure_coin_names(isolated_party.id, 'Los', 'Lose').unwrap()

    settings = coin_service.configure_coin_names(
        isolated_party.id, '', ' '
    ).unwrap()

    assert settings.coin_name_singular is None
    assert settings.coin_name_plural is None


def test_configure_coin_names_needs_both_names(isolated_party):
    result = coin_service.configure_coin_names(isolated_party.id, None, 'Lose')

    assert result.is_err()
    assert (
        coin_service.get_coin_settings(isolated_party.id).coin_name_plural
        is None
    )
