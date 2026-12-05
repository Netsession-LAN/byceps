"""
byceps.services.tournament.stage_seeds
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The seeds a stage was drawn with.

The seeds of the participants belong to the whole tournament: drawing a
stage seeds its participants from 1 and moves the seeds of all others
behind them (see `seed_order`). A stage that was drawn before keeps its
pairings, but its participants would then show other seeds. So the
generation remembers the seeds with the stage.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterable
from uuid import UUID

from .dbmodels import DbTournamentStage
from .models import Participant, ParticipantID, Stage


DRAWN_SEEDS_SETTING_KEY = 'drawn_seeds'


def remember_drawn_seeds(
    db_stage: DbTournamentStage, participants: Iterable[Participant]
) -> None:
    """Keep the seeds of the participants the stage is drawn with."""
    settings = dict(db_stage.settings_json or {})
    settings[DRAWN_SEEDS_SETTING_KEY] = {
        str(participant.id): participant.seed
        for participant in participants
        if participant.seed is not None
    }
    db_stage.settings_json = settings


def find_drawn_seeds(stage: Stage) -> dict[ParticipantID, int] | None:
    """Return the seeds the stage was drawn with, by participant, or
    `None` if the stage has not remembered them (drawn before)."""
    seeds = (stage.settings or {}).get(DRAWN_SEEDS_SETTING_KEY)
    if not isinstance(seeds, dict):
        return None

    return {
        ParticipantID(UUID(participant_id)): seed
        for participant_id, seed in seeds.items()
        if isinstance(seed, int)
    }
