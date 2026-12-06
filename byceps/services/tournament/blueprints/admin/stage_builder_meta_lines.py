"""
byceps.services.tournament.blueprints.admin.stage_builder_meta_lines
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meta lines on the stage builder role of a stage (see
`stage_builder_summary_lines`).

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from byceps.services.tournament.models import Stage, StageType


# stage meta


def build_stage_builder_role_meta(
    stage: Stage, settings: dict, role
) -> tuple[str, list[str]]:
    """Return the role label and the role's lines."""
    if role == 'preliminary':
        return _build_preliminary_meta(stage, settings)
    if role == 'preliminary_round':
        return _build_preliminary_round_meta(stage, settings)
    if role == 'main_round':
        return _build_main_round_meta(stage, settings)
    if role == 'preliminary_group':
        return _build_preliminary_group_meta(settings)
    return _build_main_meta(stage, settings)


def _build_preliminary_meta(
    stage: Stage, settings: dict
) -> tuple[str, list[str]]:
    role_label = (
        gettext('Stage builder: preliminary round overview')
        if stage.type == StageType.round_robin_groups
        else gettext('Stage builder: preliminary round')
    )
    lines = []
    if stage.type == StageType.round_robin_groups:
        lines.extend(_build_preliminary_round_robin_meta_lines(settings))
    elif stage.type == StageType.swiss:
        lines.append(
            gettext(
                'Swiss qualifies into the main stage via the overall standings.'
            )
        )
    elif settings.get('builder_materialized_stage_ids'):
        lines.append(
            gettext(
                'This preliminary round overview contains its own round stages, which are prepared one after another.'
            )
        )
    return role_label, lines


def _build_preliminary_round_robin_meta_lines(settings: dict) -> list[str]:
    lines = [
        gettext(
            'This stage is only the overview of the group stage. Its matches belong to the group stages.'
        ),
        gettext('Round robin groups are distributed evenly during generation.'),
        gettext('Qualification: equal number per group'),
    ]
    if settings.get('builder_materialized_group_stage_ids'):
        lines.append(
            gettext(
                'This overview has already been materialized into actual group stages.'
            )
        )
    return lines


def _get_builder_label() -> str:
    return gettext('Stage builder')


def _build_preliminary_round_meta(
    stage: Stage, settings: dict
) -> tuple[str, list[str]]:
    role_label = (
        _get_builder_label()
        if stage.type == StageType.ffa_flatout2_single_elimination
        else gettext(
            'Stage builder: preliminary round %(title)s',
            title=settings.get('builder_display_title') or '?',
        )
    )
    return role_label, [
        gettext('Participant source: qualifiers of the preliminary round')
    ]


def _build_main_round_meta(
    stage: Stage, settings: dict
) -> tuple[str, list[str]]:
    role_label = (
        _get_builder_label()
        if stage.type == StageType.ffa_flatout2_single_elimination
        else gettext(
            'Stage builder: main stage %(title)s',
            title=settings.get('builder_display_title') or '?',
        )
    )
    return role_label, [
        gettext('Participant source: qualifiers of the previous stage')
    ]


def _build_preliminary_group_meta(settings: dict) -> tuple[str, list[str]]:
    role_label = gettext(
        'Stage builder: preliminary round group %(label)s',
        label=settings.get('builder_group_label') or '?',
    )
    lines = [gettext('Participant source: fixed group assignment')]
    qualifier_top_n = settings.get('builder_group_qualifier_top_n')
    if qualifier_top_n:
        lines.append(
            gettext(
                'Qualification: top %(top_n)s into the main stage',
                top_n=qualifier_top_n,
            )
        )
    return role_label, lines


def _build_main_meta(stage: Stage, settings: dict) -> tuple[str, list[str]]:
    role_label = (
        _get_builder_label()
        if stage.type == StageType.ffa_flatout2_single_elimination
        else gettext('Stage builder: main stage')
    )
    if settings.get('builder_preliminary_stage_id'):
        line = gettext('Participant source: automatic qualification')
    else:
        line = gettext('Participant source: directly ready participants')
    return role_label, [line]
