"""
byceps.services.tournament.blueprints.admin.stage_builder_review_lines
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Text lines of the preview on the review step of the stage builder
(Turnierplaner) wizard (see `stage_builder_helpers`).

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from byceps.services.tournament.blueprints.admin.stage_builder_review_ffa_lines import (
    _build_ffa_lines,
)
from byceps.services.tournament.blueprints.admin.stage_builder_summary_lines import (
    build_group_size_summary_lines,
    get_group_materialization_line,
    get_group_qualification_line,
    get_round_robin_strategy_line,
)
from byceps.services.tournament.models import StageType
from byceps.util.result import Err, Ok, Result


FFA_MAIN_STAGE_TYPES = frozenset(
    [
        StageType.ffa_single_elimination,
        StageType.ffa_flatout2_single_elimination,
    ]
)


def parse_review_plan_arguments(
    state: dict,
) -> tuple[StageType, int, StageType | None] | None:
    """Return main stage type, main stage size and preliminary type, or
    `None` if the state is incomplete or invalid."""
    try:
        main_stage_type = StageType(state['main_stage_type'])
        main_stage_size = int(state['main_stage_size'])
    except KeyError, TypeError, ValueError:
        return None

    preliminary_type_result = _parse_preliminary_type(state)
    if preliminary_type_result.is_err():
        return None

    return main_stage_type, main_stage_size, preliminary_type_result.unwrap()


def _parse_preliminary_type(state: dict) -> Result[StageType | None, None]:
    if not state.get('use_preliminary'):
        return Ok(None)

    raw_preliminary_type = state.get('preliminary_type')
    if not raw_preliminary_type:
        return Err(None)
    try:
        return Ok(StageType(raw_preliminary_type))
    except ValueError:
        return Err(None)


def build_review_preview_lines(
    preview: dict,
    main_stage_type: StageType,
    main_stage_size: int,
    preliminary_type: StageType | None,
) -> list[str]:
    lines = [
        gettext(
            'Current generation basis: %(count)s ready participants',
            count=preview['participant_count'],
        )
    ]

    if main_stage_type in FFA_MAIN_STAGE_TYPES:
        lines.extend(
            _build_ffa_lines(preview, main_stage_type, main_stage_size)
        )
    else:
        lines.extend(
            _build_duel_lines(preview, main_stage_size, preliminary_type)
        )

    return lines


# duel main stage


def _build_duel_lines(
    preview: dict, main_stage_size: int, preliminary_type: StageType | None
) -> list[str]:
    notice = _get_duel_notice(preview, main_stage_size, preliminary_type)
    if notice is not None:
        return [notice]
    if preliminary_type == StageType.round_robin_groups:
        return _build_round_robin_lines(preview, main_stage_size)
    if preliminary_type == StageType.swiss:
        return [_get_swiss_line(preview, main_stage_size)]
    return []


def _get_duel_notice(
    preview: dict, main_stage_size: int, preliminary_type: StageType | None
) -> str | None:
    """Return the notice if no preliminary round can be planned."""
    if preview['participant_count'] < 2:
        return gettext(
            'Fewer than 2 ready participants: matches can only be generated from 2 onwards.'
        )
    if preview['participant_count'] <= main_stage_size:
        return gettext(
            'With the current number of ready participants, no preliminary round is needed. The main stage is generated directly, an existing preliminary round is skipped.'
        )
    if preliminary_type is None:
        return gettext(
            'With the current number of ready participants, a preliminary round would be needed. Without a preliminary round, the later generation of the main stage would be blocked.'
        )
    return None


def _build_round_robin_lines(preview: dict, main_stage_size: int) -> list[str]:
    lines = [
        get_round_robin_strategy_line(preview.get('round_robin_builder_mode')),
        gettext('Groups: %(count)s', count=preview.get('group_count')),
    ]
    group_sizes = preview.get('group_sizes', [])
    if group_sizes:
        lines.extend(build_group_size_summary_lines(group_sizes))
    qualifiers_per_group = preview.get('qualifiers_per_group')
    if qualifiers_per_group:
        lines.append(
            get_group_qualification_line(qualifiers_per_group, main_stage_size)
        )
    lines.append(get_group_materialization_line())
    if preview.get('match_count') is not None:
        lines.append(
            gettext(
                '%(count)s preliminary round matches in total',
                count=preview['match_count'],
            )
        )
    return lines


def _get_swiss_line(preview: dict, main_stage_size: int) -> str:
    return gettext(
        'Swiss preliminary round: threshold %(threshold)s/%(threshold)s, %(round_count)s rounds, qualification top %(size)s overall',
        threshold=preview.get('swiss_threshold'),
        round_count=preview.get('round_count'),
        size=main_stage_size,
    )
