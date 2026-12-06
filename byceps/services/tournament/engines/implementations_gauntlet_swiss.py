"""
byceps.services.tournament.engines.implementations_gauntlet_swiss
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Gauntlet and Swiss engines.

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
from .engine_pairings import build_swiss_specs
from .implementations_mixins import (
    _AtLeastTwoParticipantsMixin,
    _NoAdvancementMixin,
    _ScoreStandingsMixin,
    _SortedScoreStandingsMixin,
    _WinnerMovesOnMixin,
)
from .implementations_settings import (
    _get_swiss_round_count_from_settings,
    _get_swiss_threshold,
)


class _GauntletEngine(
    _AtLeastTwoParticipantsMixin,
    _WinnerMovesOnMixin,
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

        ordered = list(participant_ids)
        specs = [_build_gauntlet_opening_spec(ordered[0], ordered[1])]
        specs.extend(
            _build_gauntlet_challenge_spec(index, participant_id)
            for index, participant_id in enumerate(ordered[2:], start=2)
        )
        return Ok(specs)


def _build_gauntlet_opening_spec(
    participant_id_1: ParticipantID, participant_id_2: ParticipantID
) -> MatchSpec:
    return MatchSpec(
        round_no=1,
        match_no=1,
        state='ready',
        slots=[
            SlotSpec(
                slot_no=1, participant_id=participant_id_1, source_match_no=None
            ),
            SlotSpec(
                slot_no=2, participant_id=participant_id_2, source_match_no=None
            ),
        ],
    )


def _build_gauntlet_challenge_spec(
    index: int, participant_id: ParticipantID
) -> MatchSpec:
    """The winner of the previous match meets the next challenger."""
    return MatchSpec(
        round_no=index,
        match_no=index,
        state='pending',
        slots=[
            SlotSpec(slot_no=1, participant_id=None, source_match_no=index - 1),
            SlotSpec(
                slot_no=2, participant_id=participant_id, source_match_no=None
            ),
        ],
    )


class _SwissEngine(
    _NoAdvancementMixin, _SortedScoreStandingsMixin, StageEngine
):
    mode = TournamentMode.duel

    def validate(
        self, stage: Stage, participant_ids: list[ParticipantID]
    ) -> Result[None, str]:
        if len(participant_ids) < 2:
            return Err(gettext('At least 2 participants are required.'))

        threshold = _get_swiss_threshold(stage.settings)
        if threshold is not None and threshold not in {2, 3, 4}:
            return Err('Swiss requires a valid threshold.')

        round_count = _get_swiss_round_count_from_settings(stage.settings)
        if round_count < 1:
            return Err('Swiss requires at least 1 round.')
        if threshold is None and round_count % 2 == 0:
            return Err(
                gettext(
                    'Swiss requires an odd number of rounds so that the win and loss '
                    'thresholds are equal.'
                )
            )

        return Ok(None)

    def generate(
        self, stage: Stage, participant_ids: list[ParticipantID]
    ) -> Result[list[MatchSpec], str]:
        validation_result = self.validate(stage, participant_ids)
        if validation_result.is_err():
            return Err(validation_result.unwrap_err())

        round_count = _get_swiss_round_count_from_settings(stage.settings)
        return Ok(build_swiss_specs(participant_ids, round_count))
