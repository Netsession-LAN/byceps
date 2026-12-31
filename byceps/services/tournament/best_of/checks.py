"""
byceps.services.tournament.best_of.checks
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The score of a series must show its winner: the winner has won exactly
the majority of the games, the loser fewer.

Only a duel result with a score for each side is checked; a result
without one (e.g. only the winner) and a walkover are taken as they
are, and so are results stored before the format was set.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask_babel import gettext

from byceps.services.tournament.result_checks import ResultToCheck

from .series import get_game_count
from .settings import get_wins_needed


def check_result(result: ResultToCheck) -> str | None:
    """Return why the result does not fit the series, if so (result
    check)."""
    game_count = get_game_count(result.match)
    if game_count is None:
        return None

    return check_series_score(game_count, result.winner_slot, result.score)


def check_series_score(
    game_count: int, winner_slot: int | None, score: dict[str, Any]
) -> str | None:
    """Return why the score does not fit a series of that many games,
    if so."""
    wins_by_slot_no = _read_wins(score)
    if wins_by_slot_no is None or winner_slot not in wins_by_slot_no:
        return None

    wins_needed = get_wins_needed(game_count)
    winner_wins = wins_by_slot_no[winner_slot]
    loser_wins = max(
        wins
        for slot_no, wins in wins_by_slot_no.items()
        if slot_no != winner_slot
    )
    if winner_wins == wins_needed and loser_wins < wins_needed:
        return None

    return gettext(
        'A best of %(game_count)s is won with %(wins)s games, the loser '
        'has fewer.',
        game_count=game_count,
        wins=wins_needed,
    )


def _read_wins(score: dict[str, Any]) -> dict[int, int] | None:
    """Return the games won by slot number of a duel, if the score has
    a number for both sides."""
    raw_slots = score.get('slots')
    if score.get('walkover') or not isinstance(raw_slots, dict):
        return None
    if len(raw_slots) != 2:
        return None

    try:
        return {
            int(slot_no): int(str(value).strip())
            for slot_no, value in raw_slots.items()
        }
    except TypeError, ValueError:
        return None
