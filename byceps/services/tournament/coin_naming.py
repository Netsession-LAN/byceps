"""
byceps.services.tournament.coin_naming
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The name of a party's coins: a name of its own in singular and plural,
or the translated default "coin"/"coins".

Texts insert the name through the arguments of
`get_coin_name_arguments`, e.g. `gettext('Adjust %(coins)s', **names)`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext, ngettext

from byceps.util.result import Err, Ok, Result

from .models import CoinSettings


def get_coin_name(settings: CoinSettings, count: int) -> str:
    """Return the name for that many coins, e.g. "coin" or "coins"."""
    if settings.coin_name_singular and settings.coin_name_plural:
        if count == 1:
            return settings.coin_name_singular
        return settings.coin_name_plural

    return ngettext('coin', 'coins', count)


def format_coin_amount(settings: CoinSettings, count: int) -> str:
    """Return the amount with the name, e.g. "3 coins"."""
    return f'{count} {get_coin_name(settings, count)}'


def get_coin_name_arguments(settings: CoinSettings) -> dict[str, str]:
    """Return the name as `coin`, `coins` and, capitalized for the
    beginning of a sentence, `coin_title` and `coins_title`.
    """
    coin = get_coin_name(settings, 1)
    coins = get_coin_name(settings, 2)

    return {
        'coin': coin,
        'coins': coins,
        'coin_title': _capitalize(coin),
        'coins_title': _capitalize(coins),
    }


def _capitalize(name: str) -> str:
    return name[:1].upper() + name[1:]


def normalize_coin_names(
    singular: str | None, plural: str | None
) -> Result[tuple[str | None, str | None], str]:
    """Return both names stripped, or both as `None` if both are empty.

    A name of its own needs both the singular and the plural.
    """
    singular = (singular or '').strip() or None
    plural = (plural or '').strip() or None

    if (singular is None) != (plural is None):
        return Err(
            gettext(
                'Please enter the name in singular and plural, '
                'or leave both empty.'
            )
        )

    return Ok((singular, plural))
