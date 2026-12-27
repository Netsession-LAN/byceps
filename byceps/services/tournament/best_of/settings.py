"""
byceps.services.tournament.best_of.settings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The settings of a duel stage that this extension reads. None of them is
set by default; then a match is not a series, has no tag and accepts
every score – as without this extension.

`best_of` is the number of games of every match of the stage.

`best_of_by_round` is the number for some rounds, by key: `semi` (the
semi-finals and the rest of the knockout stage; in a double elimination
stage, the semi-final of the winner bracket and the final of the loser
bracket), `final` (the final; in a double elimination stage, the final
of the winner bracket and the grand final) or a round number (as a
string). A round number wins over `semi` and `final`, and those win
over `best_of`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from byceps.services.tournament.models import StageType


BEST_OF = 'best_of'
BEST_OF_BY_ROUND = 'best_of_by_round'

SETTING_KEYS = (BEST_OF, BEST_OF_BY_ROUND)

ROLE_SEMI = 'semi'
ROLE_FINAL = 'final'

# The numbers of games a series may have.
GAME_COUNTS = (1, 3, 5, 7, 9)

# Only knockout stages have semi-finals and finals.
KNOCKOUT_STAGE_TYPES = frozenset(
    [StageType.single_elimination, StageType.double_elimination]
)

# Only duels are played as series.
DUEL_STAGE_TYPES = frozenset(
    [
        StageType.single_elimination,
        StageType.double_elimination,
        StageType.round_robin_groups,
        StageType.league,
        StageType.swiss,
    ]
)


def is_game_count(value: Any) -> bool:
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and value in GAME_COUNTS
    )


def get_stage_game_count(settings: dict[str, Any] | None) -> int | None:
    value = (settings or {}).get(BEST_OF)
    return value if is_game_count(value) else None


def get_game_counts_by_round(settings: dict[str, Any] | None) -> dict[str, int]:
    """Return the valid numbers by round key."""
    raw_value = (settings or {}).get(BEST_OF_BY_ROUND)
    if not isinstance(raw_value, dict):
        return {}

    return {
        str(key): value
        for key, value in raw_value.items()
        if is_game_count(value)
    }


def has_series(settings: dict[str, Any] | None) -> bool:
    return get_stage_game_count(settings) is not None or bool(
        get_game_counts_by_round(settings)
    )


def needs_roles(settings: dict[str, Any] | None) -> bool:
    """Return `True` if the number depends on the semi-final or final."""
    by_round = get_game_counts_by_round(settings)
    return ROLE_SEMI in by_round or ROLE_FINAL in by_round


def resolve_game_count(
    settings: dict[str, Any] | None, round_no: int, role: str | None
) -> int | None:
    """Return the number of games of a match in that round and role
    (`semi`, `final` or `None`), if it is a series."""
    by_round = get_game_counts_by_round(settings)
    for key in (str(round_no), role):
        if key is not None and key in by_round:
            return by_round[key]

    if role == ROLE_FINAL and ROLE_SEMI in by_round:
        return by_round[ROLE_SEMI]

    return get_stage_game_count(settings)


def get_wins_needed(game_count: int) -> int:
    return game_count // 2 + 1
