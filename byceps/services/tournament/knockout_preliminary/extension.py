"""
byceps.services.tournament.knockout_preliminary.extension
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Hooks the knockout preliminary round into the tournament core: a stage
template puts a single elimination stage in front of a single or double
elimination main stage, with the choice to play it out or to stop it
early; the engine cuts the bracket, and the stage is ranked by the
round each participant reached.

Everything is registered once, when this module is imported. Without
the template, no stage gets the setting, and everything works as
without this extension.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.tournament.engines.registry import wrap_stage_engine
from byceps.services.tournament.models import StageFamily, StageType
from byceps.services.tournament.stage_pairs import (
    register_stage_pair,
    StagePair,
)
from byceps.services.tournament.stage_ranking import register_stage_ranker
from byceps.services.tournament.stage_templates import register_stage_template

from .engine import PlayUntilRemainingEngine
from .ranker import rank_knockout_preliminary
from .template import KNOCKOUT_PRELIMINARY_TEMPLATE


MAIN_STAGE_TYPES = [
    StageType.single_elimination,
    StageType.double_elimination,
]


def _register() -> None:
    for main_type in MAIN_STAGE_TYPES:
        register_stage_pair(
            StagePair(
                family=StageFamily.duel,
                preliminary_type=StageType.single_elimination,
                main_type=main_type,
            )
        )
    register_stage_template(KNOCKOUT_PRELIMINARY_TEMPLATE)
    wrap_stage_engine(StageType.single_elimination, PlayUntilRemainingEngine)
    register_stage_ranker(rank_knockout_preliminary)


_register()
