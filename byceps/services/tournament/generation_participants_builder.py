"""
byceps.services.tournament.generation_participants_builder
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Participant selection for stage builder main stages: the main stage
size decision and the fixed participants.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from uuid import UUID

from flask_babel import gettext

from byceps.util.result import Err, Ok, Result

from . import domain_service
from .models import (
    Participant,
    ParticipantID,
    Stage,
)
from .stage_drawn import is_builder_preliminary_drawn
from .stage_builder_settings import (
    get_stage_builder_main_stage_size,
    is_stage_builder_v1_main_stage,
)


def _decide_by_builder_main_stage_size(
    stage: Stage, eligible_participants: list[Participant]
) -> Result[list[Participant], str] | None:
    """A builder main stage takes everybody if they fit, and refuses if
    they do not fit and there is no preliminary. Once the preliminary
    is drawn, its qualifiers advance (`None`: decided elsewhere)."""
    builder_main_stage_size = get_stage_builder_main_stage_size(stage)
    if (
        not is_stage_builder_v1_main_stage(stage)
        or builder_main_stage_size is None
    ):
        return None

    fits = len(eligible_participants) <= builder_main_stage_size
    if not stage.settings.get('builder_preliminary_stage_id'):
        return None if fits else Err(_main_stage_too_small_message())

    if fits and not is_builder_preliminary_drawn(stage):
        return Ok(eligible_participants)
    return None


def _main_stage_too_small_message() -> str:
    return gettext(
        'The current number of ready participants exceeds the configured '
        'main stage size. Enable a preliminary round or reduce the '
        'participant base.'
    )


def _select_builder_fixed_participants(
    stage: Stage, all_tournament_participants: list[Participant]
) -> Result[list[Participant], str]:
    """The participants the stage builder assigned to a group."""
    fixed_participant_ids = _parse_builder_fixed_participant_ids(stage)

    if not fixed_participant_ids:
        return Err(gettext('The participant list of the group is empty.'))

    ready_participants_by_id = {
        participant.id: participant
        for participant in domain_service.select_ready_participants(
            all_tournament_participants
        )
    }
    selected_participants = [
        ready_participants_by_id[participant_id]
        for participant_id in fixed_participant_ids
        if participant_id in ready_participants_by_id
    ]
    if len(selected_participants) < 2:
        return Err(gettext('Too few ready participants for this group.'))
    return Ok(selected_participants)


def _parse_builder_fixed_participant_ids(stage: Stage) -> list[ParticipantID]:
    fixed_participant_ids: list[ParticipantID] = []
    for raw_participant_id in (stage.settings or {}).get(
        'builder_fixed_participant_ids', []
    ):
        try:
            fixed_participant_ids.append(
                ParticipantID(UUID(str(raw_participant_id)))
            )
        except ValueError:
            continue
    return fixed_participant_ids
