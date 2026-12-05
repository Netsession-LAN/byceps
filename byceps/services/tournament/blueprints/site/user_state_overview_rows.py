"""
byceps.services.tournament.blueprints.site.user_state_overview_rows
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The current user's matches on the tournament overview page.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask import url_for
from flask_babel import format_datetime, gettext

from byceps.services.tournament.models import MatchState
from byceps.services.tournament.score_display import get_score_display

from .flatout2_public_rendering import get_flatout2_host_participant_id
from .match_render_data import MatchLookups
from .match_state_labels import public_state_label
from .stage_filters import _is_flatout2_stage


def _collect_opponent_names(
    slots, participants_by_id, current_participant_id
) -> list[str]:
    opponent_names = []
    for slot in slots:
        if slot.participant_id == current_participant_id:
            continue

        participant = participants_by_id.get(slot.participant_id)
        if participant is not None:
            opponent_names.append(participant.name)
        elif slot.participant_id is None:
            opponent_names.append(gettext('Bye'))

    return opponent_names


def _get_result_score_display(result):
    if result is None:
        return None

    return get_score_display(result.score)


def _build_opponent_label(
    is_flatout2_match: bool, participant_count: int, opponent_names
) -> str:
    if is_flatout2_match:
        return gettext(
            'Heat with %(count)s participants',
            count=participant_count,
        )

    return ', '.join(opponent_names) if opponent_names else gettext('Bye')


def _get_stage_name(match, stages_by_id) -> str:
    return (
        stages_by_id[match.stage_id].name
        if match.stage_id in stages_by_id
        else '-'
    )


def _build_scheduled_at_label(match) -> str:
    return (
        format_datetime(match.scheduled_at, 'short')
        if match.scheduled_at is not None
        else '-'
    )


def _build_current_user_overview_match_row(
    tournament, match, slots, data: MatchLookups, current_participant_id
) -> dict:
    is_flatout2_match = _is_flatout2_stage(
        data.stages_by_id.get(match.stage_id)
    )
    participant_count = len(
        [slot for slot in slots if slot.participant_id is not None]
    )
    opponent_names = _collect_opponent_names(
        slots, data.participants_by_id, current_participant_id
    )
    result = data.results_by_match_id.get(match.id)
    score_display = _get_result_score_display(result)

    return {
        'match': match,
        'url': url_for(
            'tournament.view_match',
            slug=tournament.slug,
            match_id=match.id,
        ),
        'match_label': data.match_labels_by_id.get(
            match.id, f'{gettext("Match")} #{match.match_no}'
        ),
        'stage_name': _get_stage_name(match, data.stages_by_id),
        'stage_order_no': _get_stage_order_no(match, data.stages_by_id),
        'opponent_label': _build_opponent_label(
            is_flatout2_match, participant_count, opponent_names
        ),
        'scheduled_at_label': _build_scheduled_at_label(match),
        'state_label': public_state_label(match.state),
        'score_display': score_display,
        'is_flatout2_match': is_flatout2_match,
        'is_host': (
            get_flatout2_host_participant_id(match)
            == str(current_participant_id)
        ),
    }


def _get_stage_order_no(match, stages_by_id) -> int:
    stage = stages_by_id.get(match.stage_id)
    return stage.order_no if stage is not None else 0


def _current_user_overview_match_sort_key(row) -> tuple:
    # By stage first: a stage may be scheduled before an earlier one.
    return (
        row['match'].state == MatchState.completed,
        row['stage_order_no'],
        row['match'].scheduled_at or datetime.max,
        row['match'].round_no,
        row['match'].match_no,
    )


def build_current_user_overview_match_rows(
    tournament, matches, data: MatchLookups, current_participant_id
):
    if current_participant_id is None:
        return []

    rows = []

    for match in matches:
        slots = data.slots_by_match_id.get(match.id, [])
        if not any(
            slot.participant_id == current_participant_id for slot in slots
        ):
            continue

        rows.append(
            _build_current_user_overview_match_row(
                tournament, match, slots, data, current_participant_id
            )
        )

    return sorted(rows, key=_current_user_overview_match_sort_key)
