"""
byceps.services.tournament.blueprints.admin.stage_builder_generation_summary_lines
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Summary lines on the generation form of a stage builder stage
(see `stage_builder_summary_lines`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext, ngettext

from byceps.services.tournament.blueprints.admin.stage_builder_summary_lines import (
    build_group_size_summary_lines,
    get_group_materialization_line,
    get_group_qualification_line,
    get_round_robin_builder_mode,
    get_round_robin_strategy_line,
)
from byceps.services.tournament.engines.bracket_helpers import (
    distribute_evenly,
)
from byceps.services.tournament.generation_participants import (
    is_builder_preliminary_skipped,
)
from byceps.services.tournament.models import Stage, StageType


# generation summary


def build_preliminary_generation_summary_lines(
    stage: Stage,
    settings: dict,
    participant_count: int,
    match_count: int | None,
) -> list[str]:
    main_stage_size = settings.get('builder_main_stage_size')
    if stage.type == StageType.round_robin_groups:
        return _build_round_robin_generation_summary_lines(
            stage, settings, participant_count, match_count
        )
    if stage.type == StageType.swiss and main_stage_size:
        return [
            gettext(
                'Qualification: top %(size)s overall from Swiss into the main stage',
                size=main_stage_size,
            )
        ]
    return []


def _build_round_robin_generation_summary_lines(
    stage: Stage,
    settings: dict,
    participant_count: int,
    match_count: int | None,
) -> list[str]:
    main_stage_size = settings.get('builder_main_stage_size')
    group_count = settings.get('group_count')
    qualifiers_per_group = settings.get('builder_resolved_qualifiers_per_group')

    lines = _build_round_robin_strategy_lines(
        get_round_robin_builder_mode(stage, settings), group_count
    )
    if group_count:
        lines.append(gettext('Groups: %(count)s', count=group_count))
    lines.extend(_build_resolved_group_size_lines(settings))
    if qualifiers_per_group and main_stage_size:
        lines.append(
            get_group_qualification_line(qualifiers_per_group, main_stage_size)
        )
    if group_count:
        lines.extend(
            build_group_size_summary_lines(
                distribute_evenly(participant_count, int(group_count))
            )
        )
    if match_count is not None:
        lines.append(
            ngettext(
                '%(num)s preliminary round match in total',
                '%(num)s preliminary round matches in total',
                match_count,
            )
        )
    lines.extend(_build_round_robin_generation_notes())
    return lines


def _build_round_robin_strategy_lines(
    round_robin_builder_mode, group_count
) -> list[str]:
    lines = [get_round_robin_strategy_line(round_robin_builder_mode)]
    if round_robin_builder_mode == 'manual_group_count' and group_count:
        lines.append(
            ngettext(
                'Set manually: %(num)s group',
                'Set manually: %(num)s groups',
                group_count,
            )
        )
    return lines


def _build_resolved_group_size_lines(settings: dict) -> list[str]:
    min_group_size = settings.get('builder_resolved_group_size_min')
    max_group_size = settings.get('builder_resolved_group_size_max')
    if not (min_group_size and max_group_size):
        return []

    if min_group_size == max_group_size:
        return [
            gettext(
                'Group size: %(size)s participants',
                size=min_group_size,
            )
        ]

    return [
        gettext(
            'Group sizes: %(min)s to %(max)s participants',
            min=min_group_size,
            max=max_group_size,
        )
    ]


def _build_round_robin_generation_notes() -> list[str]:
    return [
        get_group_materialization_line(),
        gettext(
            'The round table below shows global rounds across all groups. Round 1 means the first round of play in each group.'
        ),
        gettext(
            'For preliminary rounds of a template, round count and group size are derived from the currently ready participants and are therefore not stored as fixed stage values.'
        ),
    ]


def get_main_generation_summary_line(stage: Stage) -> str:
    if not (stage.settings or {}).get('builder_preliminary_stage_id'):
        return gettext(
            'This main stage is generated directly from ready participants.'
        )

    # The same decision the generation makes. The generation basis cannot
    # be used: after the preliminary it is the qualifiers, who exactly fill
    # the main stage.
    if is_builder_preliminary_skipped(stage):
        return gettext(
            'The preliminary round is currently not needed. The main stage is generated directly from the ready participants.'
        )

    return gettext(
        'The main stage is fed by the qualifiers of the preliminary round.'
    )
