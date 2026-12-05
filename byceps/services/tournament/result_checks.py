"""
byceps.services.tournament.result_checks
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Checks of a result before it is stored.

By default, every result that the core accepts is stored. Extensions
can register a check that refuses some results (e.g. a score that does
not fit the format of the match); a check returns the message that
tells why, or `None` for results it has nothing against.

Checks are asked about the results that players report and that admins
enter or accept, but never about a walkover.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .extensions import load_extensions
from .match_tags import MatchRef
from .models import Stage, Tournament


@dataclass(frozen=True, kw_only=True)
class ResultToCheck:
    """A result that is about to be stored."""

    tournament: Tournament
    stage: Stage
    match: MatchRef
    winner_slot: int | None
    score: dict[str, Any]
    by_admin: bool


ResultCheck = Callable[[ResultToCheck], str | None]


_checks: list[ResultCheck] = []


def register_result_check(check: ResultCheck) -> None:
    _checks.append(check)


def get_result_refusal(result: ResultToCheck) -> str | None:
    """Return why the result must not be stored, or `None` if it may."""
    if result.score.get('walkover'):
        return None

    load_extensions()
    for check in _checks:
        refusal = check(result)
        if refusal is not None:
            return refusal

    return None
