"""
byceps.services.tournament.blueprints.admin.stage_builder_flatout2_generation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

State of the stage generation form, including the manual
FlatOut 2 configuration.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from byceps.services.tournament.blueprints.admin.stage_builder_flatout2_config import (
    parse_flatout2_round_configuration,
)
from byceps.services.tournament.blueprints.admin.stage_builder_flatout2_form import (
    build_flatout2_participant_choices,
    build_flatout2_round_defaults_by_no,
    FLATOUT2_MAX_MATCH_COUNT_PER_ROUND,
    get_dict_setting,
    get_flatout2_max_players_per_match,
    get_list_setting,
)
from byceps.services.tournament.blueprints.admin.stage_builder_flatout2_match_state import (
    Flatout2StateInput,
)
from byceps.services.tournament.blueprints.admin.stage_builder_flatout2_round_state import (
    build_flatout2_round_state,
)
from byceps.services.tournament.blueprints.admin.stage_builder_helpers import (
    get_stage_generation_block_reason,
)
from byceps.services.tournament.blueprints.admin.stage_builder_stage_display import (
    is_builder_main_stage_with_preliminary_source,
)
from byceps.services.tournament.flatout2 import (
    FLATOUT2_MAX_RACES_PER_ROUND,
    FLATOUT2_MODE_CHOICES,
    FLATOUT2_TRACK_CHOICES_BY_MODE,
    FLATOUT2_VEHICLE_CHOICES_BY_MODE,
)
from byceps.services.tournament.models import (
    Match,
    Stage,
    StageID,
    StageType,
)
from byceps.util.result import Err, Ok, Result


def is_flatout2_stage_type(stage_type: StageType | None) -> bool:
    return stage_type == StageType.ffa_flatout2_single_elimination


def _get_flatout2_total_round_count(stage: Stage) -> int | None:
    round_count = _count_flatout2_configured_rounds(stage)
    if round_count > 0:
        return round_count

    try:
        round_count = int((stage.settings or {}).get('round_count') or 0)
    except TypeError, ValueError:
        return None

    return round_count if round_count > 0 else None


def _count_flatout2_configured_rounds(stage: Stage) -> int:
    raw_rounds = (stage.settings or {}).get('flatout2_rounds')
    if not isinstance(raw_rounds, list):
        return 0

    return len(
        [raw_round for raw_round in raw_rounds if isinstance(raw_round, dict)]
    )


def _get_flatout2_generation_action_label(
    stage_matches: list[Match],
) -> str:
    return (
        gettext('Prepare stage again')
        if stage_matches
        else gettext('Prepare stage')
    )


def build_stage_generation_state(
    stage: Stage,
    stages_by_id: dict[StageID, Stage],
    matches_by_stage: dict[StageID, list[Match]],
) -> dict:
    block_reason = get_stage_generation_block_reason(
        stage,
        stages_by_id,
        matches_by_stage,
    )
    action_label = gettext('Generate seeding / matches')
    action_hint = None

    if is_flatout2_stage_type(stage.type):
        stage_matches = sorted(
            matches_by_stage.get(stage.id, []),
            key=lambda match: (match.round_no, match.match_no),
        )
        total_round_count = _get_flatout2_total_round_count(stage)
        action_label = _get_flatout2_generation_action_label(stage_matches)
        if total_round_count == 1:
            action_hint = gettext(
                'This FlatOut 2 stage consists of a single final and is prepared entirely manually.'
            )
        elif total_round_count is not None and total_round_count > 1:
            action_hint = gettext(
                'Configured: %(count)s rounds. This FlatOut 2 stage is prepared entirely manually and regenerated if needed.',
                count=total_round_count,
            )
        else:
            action_hint = gettext(
                'This FlatOut 2 stage is prepared entirely manually. Define rounds, matches, races, hosts and participants directly in the stage.'
            )

    return {
        'block_reason': block_reason,
        'locks_manual_seeding': is_builder_main_stage_with_preliminary_source(
            stage
        ),
        'action_label': action_label,
        'action_hint': action_hint,
        'has_matches': bool(matches_by_stage.get(stage.id)),
    }


def build_flatout2_generation_state(
    stage,
    *,
    participants: list,
    posted_form=None,
) -> dict:
    existing_stage_settings = stage.settings or {}
    raw_rounds = get_list_setting(existing_stage_settings, 'flatout2_rounds')
    raw_match_blueprints = get_dict_setting(
        existing_stage_settings, 'flatout2_match_blueprints'
    )
    max_players_per_match = get_flatout2_max_players_per_match(
        existing_stage_settings
    )

    participant_choices = build_flatout2_participant_choices(participants)
    participant_choice_values = {
        choice['value'] for choice in participant_choices
    }
    round_defaults_by_no = build_flatout2_round_defaults_by_no(raw_rounds)
    state_input = Flatout2StateInput(
        posted_form=posted_form,
        raw_match_blueprints=raw_match_blueprints,
        max_players_per_match=max_players_per_match,
        participant_choice_values=participant_choice_values,
    )

    rounds = [
        build_flatout2_round_state(
            stage,
            round_no,
            default_round=round_defaults_by_no.get(round_no, {}),
            state_input=state_input,
        )
        for round_no in (1,)
    ]

    return {
        'round_count': 1,
        'rounds': rounds,
        'participant_choices': participant_choices,
        **_build_flatout2_fixed_choices(),
        'max_players_per_match': max_players_per_match,
    }


def _build_flatout2_fixed_choices() -> dict:
    return {
        'mode_choices': FLATOUT2_MODE_CHOICES,
        'track_choices_by_mode': FLATOUT2_TRACK_CHOICES_BY_MODE,
        'vehicle_choices_by_mode': FLATOUT2_VEHICLE_CHOICES_BY_MODE,
        'race_count_choices': list(range(1, FLATOUT2_MAX_RACES_PER_ROUND + 1)),
        'round_count_choices': [1],
        'match_count_choices': list(
            range(1, FLATOUT2_MAX_MATCH_COUNT_PER_ROUND + 1)
        ),
    }


def parse_flatout2_generation_configuration(
    stage,
    participants,
    request_form,
) -> Result[tuple[dict, dict[tuple[int, int], dict]], str]:
    participant_ids_by_str = {
        str(participant.id): participant.id for participant in participants
    }
    max_players_per_match = get_flatout2_max_players_per_match(
        stage.settings or {}
    )
    round_count = 1

    rounds = []
    match_blueprints: dict[str, dict] = {}
    match_settings_by_round_and_match_no: dict[tuple[int, int], dict] = {}

    for round_no in (1,):
        round_result = parse_flatout2_round_configuration(
            stage,
            round_no,
            request_form,
            participant_ids_by_str,
            max_players_per_match,
        )
        if round_result.is_err():
            return Err(round_result.unwrap_err())

        round_configuration, round_match_blueprints, round_match_settings = (
            round_result.unwrap()
        )
        rounds.append(round_configuration)
        match_blueprints.update(round_match_blueprints)
        match_settings_by_round_and_match_no.update(round_match_settings)

    return Ok(
        (
            {
                'flatout2_manual_stage': True,
                'round_count': round_count,
                'flatout2_rounds': rounds,
                'flatout2_match_blueprints': match_blueprints,
            },
            match_settings_by_round_and_match_no,
        )
    )
