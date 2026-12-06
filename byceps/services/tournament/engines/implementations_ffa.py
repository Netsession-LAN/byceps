"""
byceps.services.tournament.engines.implementations_ffa
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Free-for-all engines (simple, knockout, FlatOut 2 knockout).

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import gettext

from byceps.services.tournament.models import (
    ParticipantID,
    Stage,
    TournamentMode,
)
from byceps.util.result import Err, Ok, Result

from .base import MatchSpec, SlotSpec, StageEngine
from .engine_ffa_knockouts import (
    build_ffa_first_round_specs,
    build_ffa_knockout_follow_up_specs,
    build_flatout2_follow_up_specs,
)
from .implementations_mixins import (
    _AtLeastTwoParticipantsMixin,
    _NoAdvancementMixin,
    _ScoreStandingsMixin,
    _SortedScoreStandingsMixin,
    _WinnerMovesOnMixin,
)
from .implementations_settings import (
    _get_max_players_per_match,
)


class _FfaSimpleEngine(
    _AtLeastTwoParticipantsMixin,
    _NoAdvancementMixin,
    _SortedScoreStandingsMixin,
    StageEngine,
):
    mode = TournamentMode.ffa

    def generate(
        self, stage: Stage, participant_ids: list[ParticipantID]
    ) -> Result[list[MatchSpec], str]:
        validation_result = self.validate(stage, participant_ids)
        if validation_result.is_err():
            return Err(validation_result.unwrap_err())

        slots = [
            SlotSpec(
                slot_no=index + 1,
                participant_id=participant_id,
                source_match_no=None,
            )
            for index, participant_id in enumerate(participant_ids)
        ]
        return Ok(
            [
                MatchSpec(
                    round_no=1,
                    match_no=1,
                    state='ready',
                    slots=slots,
                )
            ]
        )


class _FfaBracketEngine(_WinnerMovesOnMixin, _ScoreStandingsMixin, StageEngine):
    """FFA knockout: a first round of groups, then follow-up matches."""

    mode = TournamentMode.ffa

    def validate(
        self, stage: Stage, participant_ids: list[ParticipantID]
    ) -> Result[None, str]:
        if len(participant_ids) < 2:
            return Err(gettext('At least 2 participants are required.'))

        return self._validate_max_players(
            _get_max_players_per_match(stage.settings)
        )

    def generate(
        self, stage: Stage, participant_ids: list[ParticipantID]
    ) -> Result[list[MatchSpec], str]:
        validation_result = self.validate(stage, participant_ids)
        if validation_result.is_err():
            return Err(validation_result.unwrap_err())

        max_players = _get_max_players_per_match(stage.settings)
        specs = build_ffa_first_round_specs(participant_ids, max_players)
        specs.extend(
            self._build_follow_up_specs(
                [spec.match_no for spec in specs],
                first_match_no=len(specs) + 1,
                max_players=max_players,
            )
        )
        return Ok(specs)

    def _validate_max_players(self, max_players: int) -> Result[None, str]:
        raise NotImplementedError

    def _build_follow_up_specs(
        self, first_round_match_nos: list[int], **kwargs
    ) -> list[MatchSpec]:
        raise NotImplementedError


class _FfaKnockoutEngine(_FfaBracketEngine):
    def _validate_max_players(self, max_players: int) -> Result[None, str]:
        if max_players < 2:
            return Err(
                gettext(
                    'The maximum number of players per match must be at least 2.'
                )
            )

        return Ok(None)

    def _build_follow_up_specs(
        self, first_round_match_nos: list[int], **kwargs
    ) -> list[MatchSpec]:
        return build_ffa_knockout_follow_up_specs(
            first_round_match_nos, **kwargs
        )


class _Flatout2KnockoutEngine(_FfaBracketEngine):
    qualifier_count_per_match = 3
    max_supported_players_per_match = 8

    def _validate_max_players(self, max_players: int) -> Result[None, str]:
        if max_players < self.qualifier_count_per_match * 2:
            return Err(
                gettext('FlatOut 2 requires at least 6 players per match.')
            )
        if max_players > self.max_supported_players_per_match:
            return Err(gettext('FlatOut 2 allows at most 8 players per match.'))

        return Ok(None)

    def _build_follow_up_specs(
        self, first_round_match_nos: list[int], **kwargs
    ) -> list[MatchSpec]:
        return build_flatout2_follow_up_specs(
            first_round_match_nos,
            **kwargs,
            qualifier_count_per_match=self.qualifier_count_per_match,
        )
