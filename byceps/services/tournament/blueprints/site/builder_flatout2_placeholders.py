"""
byceps.services.tournament.blueprints.site.builder_flatout2_placeholders
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Placeholder sections for FlatOut 2 builder stages that are not
materialized yet.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from .flatout2_round_helpers import (
    get_flatout2_expected_round_summaries as _get_flatout2_builder_expected_round_summaries,
)


def _build_flatout2_placeholder_match_sections(stage) -> list[dict]:
    round_summaries = _get_flatout2_builder_expected_round_summaries(stage)
    if not round_summaries:
        return []

    rounds = [
        {
            **_build_placeholder_round(round_summary),
            'time_range_label': None,
            'rows': [
                _build_placeholder_match_row(stage, round_summary, index)
                for index in _get_placeholder_match_indexes(round_summary)
            ],
        }
        for round_summary in round_summaries
    ]
    return [_build_placeholder_section(stage, rounds)]


def _build_flatout2_placeholder_bracket_sections(stage) -> list[dict]:
    round_summaries = _get_flatout2_builder_expected_round_summaries(stage)
    if not round_summaries:
        return []

    rounds = [
        {
            **_build_placeholder_round(round_summary),
            'matches': [
                _build_placeholder_bracket_item(stage, round_summary, index)
                for index in _get_placeholder_match_indexes(round_summary)
            ],
        }
        for round_summary in round_summaries
    ]
    return [_build_placeholder_section(stage, rounds)]


def _get_placeholder_match_indexes(round_summary) -> range:
    return range(1, int(round_summary['match_count']) + 1)


def _build_placeholder_section(stage, rounds: list[dict]) -> dict:
    return {
        'key': str(stage.id),
        'title': stage.name,
        'presentation': 'ffa',
        'rounds': rounds,
    }


def _build_placeholder_round(round_summary) -> dict:
    return {
        'round_no': int(round_summary['round_no']),
        'display_round_no': int(round_summary['round_no']),
        'display_title': str(round_summary['display_title']),
    }


def _build_placeholder_match_common(stage, round_summary, index: int) -> dict:
    match_count = int(round_summary['match_count'])
    return {
        'match': {
            'id': f'planned-{stage.id}-{round_summary["round_no"]}-{index}',
        },
        'match_label': (
            gettext('Match')
            if match_count == 1
            else f'{gettext("Match")} #{index}'
        ),
        'participant_count': 0,
        'slot_capacity': int(round_summary['max_heat_size']),
        'score_display': gettext('TBA'),
        'has_result': False,
        'host_name': None,
        'is_placeholder': True,
        'url': None,
    }


def _build_placeholder_match_row(stage, round_summary, index: int) -> dict:
    return {
        **_build_placeholder_match_common(stage, round_summary, index),
        'participants': [],
        'is_struck': False,
        'show_kills': False,
        'host_participant_id': '',
        'round_races': [],
    }


def _build_placeholder_bracket_item(stage, round_summary, index: int) -> dict:
    return {
        **_build_placeholder_match_common(stage, round_summary, index),
        'source_match_ids': [],
        'round_match_index': index - 1,
    }
