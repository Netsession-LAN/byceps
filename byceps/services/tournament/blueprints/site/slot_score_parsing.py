"""
byceps.services.tournament.blueprints.site.slot_score_parsing
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Scores per slot, from explicit slot scores, the display score or the
winner.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .match_score_display import (
    _parse_display_slot_scores,
)


def build_slot_scores_by_match_id(
    matches,
    slots_by_match_id,
    results_by_match_id,
) -> dict:
    slot_scores_by_match_id = {}
    for match in matches:
        slots = slots_by_match_id.get(match.id, [])
        result = results_by_match_id.get(match.id)
        slot_scores = _parse_slot_scores(slots, result)
        if slot_scores:
            slot_scores_by_match_id[match.id] = slot_scores

    return slot_scores_by_match_id


def _get_raw_slot_score(raw_slots: dict, slot):
    raw_value = raw_slots.get(str(slot.slot_no))
    if raw_value is None:
        raw_value = raw_slots.get(slot.slot_no)
    return raw_value


def _parse_explicit_slot_scores(slots, score) -> dict[int, str]:
    raw_slots = score.get('slots')
    if not isinstance(raw_slots, dict):
        return {}

    parsed_scores = {}
    for slot in slots:
        raw_value = _get_raw_slot_score(raw_slots, slot)
        if raw_value is None:
            continue

        normalized = str(raw_value).strip()
        if not normalized:
            continue

        parsed_scores[slot.slot_no] = normalized

    return parsed_scores


def _build_winner_slot_scores(slots, result) -> dict[int, str]:
    if result.winner_slot is None:
        return {}

    if len(slots) != 2:
        return {}

    return {
        slots[0].slot_no: '1'
        if result.winner_slot == slots[0].slot_no
        else '0',
        slots[1].slot_no: '1'
        if result.winner_slot == slots[1].slot_no
        else '0',
    }


def _parse_slot_scores(slots, result) -> dict[int, str]:
    if result is None:
        return {}

    if isinstance(result.score, dict) and result.score:
        parsed_scores = _parse_explicit_slot_scores(slots, result.score)
        if parsed_scores:
            return parsed_scores

    display_scores = _parse_display_slot_scores(slots, result)
    if display_scores is not None:
        return display_scores

    return _build_winner_slot_scores(slots, result)
