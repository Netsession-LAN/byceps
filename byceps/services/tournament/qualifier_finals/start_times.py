"""
byceps.services.tournament.qualifier_finals.start_times
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When the first round of a stage filled with qualifiers starts.

With a start of its own (`starts_at`), the schedule of the stage starts
there instead of with the tournament. Drawn automatically, the first
round starts as soon as possible – now, rounded up to five minutes –,
but not before the tournament, not before the stages before it are
planned to end, and not before its own start.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from byceps.services.tournament.builder_auto_generation import (
    _get_round_starts_now,
)
from byceps.services.tournament.dbmodels import DbTournamentStage
from byceps.services.tournament.models import Stage, Tournament

from .settings import get_starts_at


def find_stage_start(_tournament: Tournament, stage: Stage) -> datetime | None:
    """Return the start of the stage, if it has one of its own."""
    return get_starts_at(stage.settings)


def get_round_starts_of_automatic_draw(
    db_stage: DbTournamentStage,
) -> dict[int, datetime] | None:
    """Return when the first round starts if the stage is drawn now, or
    `None` if the stage is not scheduled."""
    round_starts = _get_round_starts_now(db_stage.tournament_id, db_stage)
    if round_starts is None:
        return None

    starts_at = get_starts_at(db_stage.settings_json)
    if starts_at is not None and starts_at > round_starts[1]:
        return {1: starts_at}

    return round_starts
