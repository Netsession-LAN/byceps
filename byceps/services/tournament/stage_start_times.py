"""
byceps.services.tournament.stage_start_times
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When the first round of a stage starts, as the base of the schedule of
its generated matches.

By default, that is the start of the tournament for every stage.
Extensions can register a resolver that returns another start for some
stages (e.g. a part of the field that plays on another day); a resolver
returns `None` for the stages it does not decide about.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from .extensions import load_extensions
from .models import Stage, Tournament


StageStartResolver = Callable[[Tournament, Stage], datetime | None]


_resolvers: list[StageStartResolver] = []


def register_stage_start_resolver(resolver: StageStartResolver) -> None:
    if resolver not in _resolvers:
        _resolvers.append(resolver)


def get_stage_starts_at(
    tournament: Tournament, stage: Stage
) -> datetime | None:
    """Return when the first round of the stage starts, if known."""
    load_extensions()
    for resolver in _resolvers:
        starts_at = resolver(tournament, stage)
        if starts_at is not None:
            return starts_at

    return tournament.starts_at
