"""
byceps.services.tournament.blueprints.admin.worklist_stages
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The rows of the work list for the stages: how far each one is, and the
action to draw it (or why that is not possible now).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask import g
from flask_babel import gettext, ngettext

from byceps.services.tournament.blueprints.extension_points import WorklistRow
from byceps.services.tournament.enum_labels import enum_label
from byceps.services.tournament.models import MatchState


_DRAWN_SETTING_KEYS = (
    'builder_materialized_stage_ids',
    'builder_materialized_group_stage_ids',
    'builder_is_container',
)


def build_stage_rows(
    tournament: Any, context: dict[str, Any]
) -> list[WorklistRow]:
    """Return a row for each stage (with its groups or rounds)."""
    return [
        _build_stage_row(tournament, row, context)
        for row in context['stage_display_rows']
    ]


def get_undrawn_stages(context: dict[str, Any]) -> list[tuple[Any, str | None]]:
    """Return the stages that are not drawn yet, each with the reason
    why it cannot be drawn now (None if it can)."""
    return [
        (
            row['stage'],
            context['stage_generation_state_by_id'][row['stage'].id][
                'block_reason'
            ],
        )
        for row in context['stage_display_rows']
        if not _is_drawn(
            row['stage'], bool(_collect_stage_matches(row, context))
        )
    ]


def _build_stage_row(
    tournament: Any, display_row: dict, context: dict[str, Any]
) -> WorklistRow:
    stage = display_row['stage']
    matches = _collect_stage_matches(display_row, context)
    state = context['stage_generation_state_by_id'][stage.id]
    return WorklistRow(
        title=stage.name,
        text=_describe_stage_progress(matches),
        state=enum_label(stage.status),
        state_class=f'status-{stage.status.value}',
        **_get_draw_action(tournament, stage, state, bool(matches)),
    )


def _collect_stage_matches(
    display_row: dict, context: dict[str, Any]
) -> list[Any]:
    stages = [display_row['stage'], *display_row.get('child_stages', [])]
    return [
        match
        for item in stages
        for match in context['matches_by_stage_lookup'].get(item.id, [])
        if _has_participant(match, context['slots_by_match_id'])
    ]


def _is_drawn(stage: Any, has_matches: bool) -> bool:
    settings = stage.settings or {}
    return has_matches or any(settings.get(key) for key in _DRAWN_SETTING_KEYS)


def _has_participant(match: Any, slots_by_match_id: dict) -> bool:
    return any(
        slot.participant_id is not None
        for slot in slots_by_match_id.get(match.id, [])
    )


def _describe_stage_progress(matches: list[Any]) -> str:
    if not matches:
        return gettext('Not drawn yet.')

    completed = sum(
        1 for match in matches if match.state == MatchState.completed
    )
    return ngettext(
        '%(completed)s of %(num)s match completed.',
        '%(completed)s of %(num)s matches completed.',
        len(matches),
        completed=completed,
    )


def _get_draw_action(
    tournament: Any, stage: Any, state: dict, is_drawn: bool
) -> dict:
    if _is_drawn(stage, is_drawn) or not g.user.has_permission(
        'tournament.manage'
    ):
        return {}

    return {
        'action_label': gettext('Draw'),
        'action_endpoint': '.view',
        'action_args': {
            'party_id': tournament.party_id,
            'tournament_id': tournament.id,
            'tab': 'seeding',
            'stage_id': stage.id,
        },
        'refusal': state['block_reason'],
    }
