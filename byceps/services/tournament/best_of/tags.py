"""
byceps.services.tournament.best_of.tags
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The format of a series as a tag of the match ("Bo3") and as display
settings for the API.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from byceps.services.tournament.match_tags import MatchRef

from .series import get_game_count


def get_tags(match: MatchRef) -> list[str]:
    """Return the tag of the series, if the match is one (match tag
    provider)."""
    game_count = get_game_count(match)
    if game_count is None:
        return []

    return [f'Bo{game_count}']


def get_display_settings(match: MatchRef) -> dict[str, Any]:
    """Return the number of games for the API, if the match is a series
    (match display settings provider)."""
    game_count = get_game_count(match)
    if game_count is None:
        return {}

    return {'best_of': game_count, 'map_count': game_count}
