"""
byceps.services.tournament.result_counting
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Whether a stored result counts.

A result counts once its match is completed. A result that still waits
for the confirmation of the other side or for the decision of the
tournament admins is stored, but does not count yet.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from .models import MatchState


def does_result_count(match) -> bool:
    """Return `True` if the result of the match counts."""
    return match.state == MatchState.completed


def select_counting_results(
    matches: Iterable[Any], results_by_match_id: dict
) -> dict:
    """Return only the results whose matches are completed."""
    return {
        match.id: results_by_match_id[match.id]
        for match in matches
        if match.id in results_by_match_id and does_result_count(match)
    }
