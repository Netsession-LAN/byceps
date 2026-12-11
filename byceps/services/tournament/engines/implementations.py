"""
byceps.services.tournament.engines.implementations
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament.models import (
    ParticipantID,
    Stage,
    TournamentMode,
)
from byceps.util.result import Err, Ok, Result

from .base import MatchSpec, StageEngine
from .bracket_helpers_slots import (
    snake_groups,
)
from .engine_pairings import build_round_robin_specs
from .implementations_elimination import (
    _DoubleEliminationEngine,
    _SingleEliminationEngine,
)
from .implementations_ffa import (
    _FfaKnockoutEngine,
    _FfaSimpleEngine,
    _Flatout2KnockoutEngine,
)
from .implementations_mixins import (
    _AtLeastTwoParticipantsMixin,
    _NoAdvancementMixin,
    _ScoreStandingsMixin,
)
from .implementations_settings import (
    _get_group_count,
    _get_round_count,
)
from .implementations_swiss import _SwissEngine


class _RoundRobinEngine(
    _AtLeastTwoParticipantsMixin,
    _NoAdvancementMixin,
    _ScoreStandingsMixin,
    StageEngine,
):
    mode = TournamentMode.duel

    def generate(
        self, stage: Stage, participant_ids: list[ParticipantID]
    ) -> Result[list[MatchSpec], str]:
        validation_result = self.validate(stage, participant_ids)
        if validation_result.is_err():
            return Err(validation_result.unwrap_err())

        round_count = _get_round_count(
            stage.settings.get('round_count'),
            participant_count=len(participant_ids),
        )

        specs, _ = build_round_robin_specs(
            participant_ids,
            round_count=round_count,
            first_match_no=1,
        )
        return Ok(specs)


class _RoundRobinGroupsEngine(
    _AtLeastTwoParticipantsMixin,
    _NoAdvancementMixin,
    _ScoreStandingsMixin,
    StageEngine,
):
    mode = TournamentMode.duel

    def generate(
        self, stage: Stage, participant_ids: list[ParticipantID]
    ) -> Result[list[MatchSpec], str]:
        validation_result = self.validate(stage, participant_ids)
        if validation_result.is_err():
            return Err(validation_result.unwrap_err())

        group_count = _get_group_count(stage.settings, len(participant_ids))
        groups = snake_groups(list(participant_ids), group_count)

        specs: list[MatchSpec] = []
        next_match_no = 1
        for group in groups:
            if len(group) < 2:
                continue
            round_count = _get_round_count(
                stage.settings.get('round_count'),
                participant_count=len(group),
            )
            group_specs, next_match_no = build_round_robin_specs(
                group,
                round_count=round_count,
                first_match_no=next_match_no,
            )
            specs.extend(group_specs)

        return Ok(specs)


def get_single_elimination_engine() -> StageEngine:
    return _SingleEliminationEngine()


def get_double_elimination_engine() -> StageEngine:
    return _DoubleEliminationEngine()


def get_double_elimination_with_double_grand_final_engine() -> StageEngine:
    return _DoubleEliminationEngine(include_double_grand_final=True)


def get_swiss_engine() -> StageEngine:
    return _SwissEngine()


def get_round_robin_groups_engine() -> StageEngine:
    return _RoundRobinGroupsEngine()


def get_league_engine() -> StageEngine:
    return _RoundRobinEngine()


def get_ffa_simple_engine() -> StageEngine:
    return _FfaSimpleEngine()


def get_ffa_single_elimination_engine() -> StageEngine:
    return _FfaKnockoutEngine()


def get_flatout2_single_elimination_engine() -> StageEngine:
    return _Flatout2KnockoutEngine()
