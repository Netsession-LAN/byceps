"""
byceps.services.tournament.engines.implementations_mixins
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Mixins shared by the engine implementations: validation and
advancement.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import gettext

from byceps.services.tournament.models import (
    MatchID,
    ParticipantID,
    Stage,
)
from byceps.util.result import Err, Ok, Result


class _AtLeastTwoParticipantsMixin:
    """Any number of participants from two on."""

    def validate(
        self, stage: Stage, participant_ids: list[ParticipantID]
    ) -> Result[None, str]:
        del stage
        if len(participant_ids) < 2:
            return Err(gettext('At least 2 participants are required.'))
        return Ok(None)


class _WinnerMovesOnMixin:
    """The winner moves into the downstream slots."""

    def advance(
        self,
        stage: Stage,
        winner_id: ParticipantID | None,
        downstream_slots: list[tuple[MatchID, int]],
    ) -> list[tuple[MatchID, int, ParticipantID | None]]:
        del stage
        if winner_id is None:
            return []

        return [
            (match_id, slot_no, winner_id)
            for match_id, slot_no in downstream_slots
        ]


class _NoAdvancementMixin:
    """Nobody moves on from a match (pairings are seeded separately)."""

    def advance(
        self,
        stage: Stage,
        winner_id: ParticipantID | None,
        downstream_slots: list[tuple[MatchID, int]],
    ) -> list[tuple[MatchID, int, ParticipantID | None]]:
        del stage, winner_id, downstream_slots
        return []
