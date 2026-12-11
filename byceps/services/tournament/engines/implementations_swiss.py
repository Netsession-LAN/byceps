"""
byceps.services.tournament.engines.implementations_swiss
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Swiss engine.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import gettext

from byceps.services.tournament.models import (
    ParticipantID,
    Stage,
    TournamentMode,
)
from byceps.util.result import Err, Ok, Result

from .base import MatchSpec, StageEngine
from .engine_pairings import build_swiss_specs
from .implementations_mixins import (
    _NoAdvancementMixin,
    _SortedScoreStandingsMixin,
)
from .implementations_settings import (
    _get_swiss_round_count_from_settings,
    _get_swiss_threshold,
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
