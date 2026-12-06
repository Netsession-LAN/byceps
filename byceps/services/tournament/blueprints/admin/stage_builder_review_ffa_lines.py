"""
byceps.services.tournament.blueprints.admin.stage_builder_review_ffa_lines
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Review lines of the stage builder for an FFA main stage (see
`stage_builder_review_lines`).

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from byceps.services.tournament.models import StageType


# FFA main stage


def _build_ffa_lines(
    preview: dict, main_stage_type: StageType, main_stage_size: int
) -> list[str]:
    lines = _build_ffa_participant_lines(preview, main_stage_size)
    lines.append(
        gettext(
            'Heat size: up to %(count)s participants per match.',
            count=preview.get('max_players_per_match') or '-',
        )
    )
    lines.append(_get_ffa_qualification_line(main_stage_type))

    if preview.get('expected_final_heat_size'):
        lines.append(
            gettext(
                'Expected final size: up to %(count)s participants in the last heat.',
                count=preview.get('expected_final_heat_size'),
            )
        )

    lines.extend(
        _build_preliminary_round_summary_lines(
            preview.get('preliminary_round_summaries', [])
        )
    )
    lines.extend(
        _build_main_round_summary_lines(
            preview.get('main_round_summaries')
            or preview.get('round_summaries', [])
        )
    )
    lines.extend(_build_ffa_match_count_lines(preview))
    return lines


def _build_ffa_participant_lines(
    preview: dict, main_stage_size: int
) -> list[str]:
    if preview.get('generation_blocked_without_preliminary'):
        return _build_ffa_blocked_lines(preview, main_stage_size)
    if preview.get('uses_preliminary'):
        return _build_ffa_preliminary_lines(preview, main_stage_size)
    return _build_ffa_direct_lines(preview)


def _build_ffa_blocked_lines(preview: dict, main_stage_size: int) -> list[str]:
    return [
        gettext(
            'With the current number of ready participants, the main stage would still be blocked: %(participant_count)s participants exceed the target size %(target_size)s.',
            participant_count=preview.get('participant_count') or 0,
            target_size=main_stage_size,
        ),
        gettext(
            'Enable a preliminary round or increase the target size of the main stage.'
        ),
    ]


def _build_ffa_preliminary_lines(
    preview: dict, main_stage_size: int
) -> list[str]:
    return [
        gettext(
            'Preliminary round active: %(participant_count)s ready participants start in %(preliminary_type)s first.',
            participant_count=preview.get('participant_count') or 0,
            preliminary_type=(
                'FlatOut 2'
                if preview.get('preliminary_type')
                == StageType.ffa_flatout2_single_elimination
                else 'FFA Single Elimination'
            ),
        ),
        gettext(
            'Afterwards exactly %(count)s participants advance to the main stage.',
            count=preview.get('main_stage_participant_count')
            or main_stage_size,
        ),
    ]


def _build_ffa_direct_lines(preview: dict) -> list[str]:
    return [
        gettext(
            'The main stage starts directly with %(count)s ready participants.',
            count=preview.get('main_stage_participant_count')
            or preview.get('participant_count')
            or 0,
        )
    ]


def _get_ffa_qualification_line(main_stage_type: StageType) -> str:
    if main_stage_type == StageType.ffa_flatout2_single_elimination:
        return gettext(
            'FlatOut 2: The top 3 of each heat qualify for the next round.'
        )

    return gettext(
        'FFA Single Elimination: The qualifiers per heat are derived automatically from the heat distribution of the following round.'
    )


def _build_preliminary_round_summary_lines(round_summaries) -> list[str]:
    if not round_summaries:
        return []

    return [gettext('Preliminary round preview:')] + [
        gettext(
            'Preliminary round %(round_no)s: %(match_count)s heats with up to %(max_heat_size)s participants',
            round_no=round_summary.get('round_no'),
            match_count=round_summary.get('match_count'),
            max_heat_size=round_summary.get('max_heat_size'),
        )
        for round_summary in round_summaries
    ]


def _build_main_round_summary_lines(round_summaries) -> list[str]:
    if not round_summaries:
        return []

    return [gettext('Main stage preview:')] + [
        gettext(
            'Main stage round %(round_no)s: %(match_count)s heats with up to %(max_heat_size)s participants',
            round_no=round_summary.get('round_no'),
            match_count=round_summary.get('match_count'),
            max_heat_size=round_summary.get('max_heat_size'),
        )
        for round_summary in round_summaries
    ]


def _build_ffa_match_count_lines(preview: dict) -> list[str]:
    lines = []
    if preview.get('preliminary_match_count') is not None:
        lines.append(
            gettext(
                '%(count)s preliminary round matches in the current preview',
                count=preview.get('preliminary_match_count'),
            )
        )
    if preview.get('main_match_count') is not None:
        lines.append(
            gettext(
                '%(count)s main stage matches in the current preview',
                count=preview.get('main_match_count'),
            )
        )
    return lines
