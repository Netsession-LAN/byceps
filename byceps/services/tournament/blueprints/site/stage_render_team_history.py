"""
byceps.services.tournament.blueprints.site.stage_render_team_history
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Match history rows of a team.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from .match_render_data import MatchLookups
from .round_based_public_rendering import _get_score_display
from .stage_filters import _is_ffa_scoring_stage, _is_flatout2_stage
from .stage_render_team_history_scores import _get_ffa_scores, _get_score_side


def build_team_history_rows(team, matches, data: MatchLookups):
    history_rows = []
    for match in matches:
        history_row = _build_team_history_row(team, match, data)
        if history_row is not None:
            history_rows.append(history_row)

    return history_rows


def _build_team_history_row(team, match, data: MatchLookups) -> dict | None:
    slots = data.slots_by_match_id.get(match.id, [])
    own_slot = _find_own_slot(slots, team)
    if own_slot is None:
        return None

    participants_by_id = data.participants_by_id
    opponents = _get_opponents(slots, team, participants_by_id)
    stage = data.stages_by_id.get(match.stage_id)
    result = data.results_by_match_id.get(match.id)
    outcome = _get_outcome(result, own_slot)

    is_ffa_scoring_match = _is_ffa_scoring_stage(stage)
    is_flatout2_match = _is_flatout2_stage(stage)
    placement, points, total_points = (
        _get_ffa_scores(stage, result, slots, own_slot)
        if is_ffa_scoring_match
        else (None, 0, 0)
    )

    return {
        'match': match,
        'is_ffa_scoring_match': is_ffa_scoring_match,
        'is_flatout2_match': is_flatout2_match,
        'match_label': data.match_labels_by_id.get(
            match.id, f'{gettext("Match")} #{match.match_no}'
        ),
        'own_slot': own_slot,
        'opponents': [opponent for opponent in opponents if opponent],
        'result': result,
        'outcome': outcome,
        'left_team_name': _get_team_name_for_slot(slots, 1, participants_by_id),
        'right_team_name': _get_team_name_for_slot(
            slots, 2, participants_by_id
        ),
        'score_display': _get_score_display(result),
        'score_left': _get_score_side(result, 0),
        'score_right': _get_score_side(result, 1),
        'left_is_own_team': own_slot.slot_no == 1,
        'right_is_own_team': own_slot.slot_no == 2,
        'left_is_bye': _is_bye_slot(slots, 1),
        'right_is_bye': _is_bye_slot(slots, 2),
        'placement': placement,
        'points': points,
        'total_points': total_points,
    }


def _find_own_slot(slots, team):
    return next(
        (
            slot
            for slot in slots
            if slot.participant_id is not None
            and slot.participant_id == team.id
        ),
        None,
    )


def _get_opponents(slots, team, participants_by_id) -> list:
    return [
        participants_by_id.get(slot.participant_id)
        for slot in slots
        if slot.participant_id is not None and slot.participant_id != team.id
    ]


def _get_outcome(result, own_slot) -> str:
    if result and result.winner_slot is not None:
        return 'win' if result.winner_slot == own_slot.slot_no else 'loss'
    return 'pending'


def _get_team_name_for_slot(slots, slot_no: int, participants_by_id) -> str:
    slot = next((item for item in slots if item.slot_no == slot_no), None)
    if slot is None:
        return '-'

    if slot.participant_id is None:
        return gettext('Bye')

    participant = participants_by_id.get(slot.participant_id)
    if participant is None:
        return gettext('TBD')

    return participant.name


def _is_bye_slot(slots, slot_no: int) -> bool:
    slot = next((item for item in slots if item.slot_no == slot_no), None)
    if slot is None:
        return False

    return slot.participant_id is None
