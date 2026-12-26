"""
byceps.services.tournament.blueprints.site.round_robin_groups_display
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Split the match overview of a "Round Robin Groups" stage into its groups,
each with its own rounds and ranking table. A league (or a single group)
gets one table.

The groups are not stored; like the service does for qualifiers, they are
derived from who plays whom: participants that meet (directly or through
others) belong to the same group.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import gettext

from byceps.services.tournament.result_counting import (
    select_counting_results,
)
from byceps.services.tournament.models import StageType

from .ranking_helpers import build_ranking_rows
from .round_robin_group_assignment import _assign_groups, _participant_ids


TABLE_STAGE_TYPES = frozenset([StageType.round_robin_groups, StageType.league])


def add_round_robin_groups(
    sections,
    stages_by_id,
    slots_by_match_id,
    results_by_match_id,
    participants_by_id,
) -> None:
    """Add a `groups` list to every section of a round robin groups or
    league stage. A league, or a single group, is one table."""
    for section in sections:
        rows = [row for round in section['rounds'] for row in round['rows']]
        if not _is_table_section(rows, stages_by_id):
            continue

        group_index_by_participant_id = _assign_groups(rows, slots_by_match_id)
        group_count = len(set(group_index_by_participant_id.values()))
        if _is_single_table(rows, stages_by_id, group_count):
            group_index_by_participant_id = dict.fromkeys(
                group_index_by_participant_id, 0
            )
            group_count = 1

        section['groups'] = [
            _build_group(
                _get_group_title(index, group_count),
                _select_group_rounds(
                    index,
                    section['rounds'],
                    group_index_by_participant_id,
                    slots_by_match_id,
                ),
                _select_group_participants(
                    index, group_index_by_participant_id, participants_by_id
                ),
                slots_by_match_id,
                results_by_match_id,
            )
            for index in range(group_count)
        ]


def _get_section_stage(rows, stages_by_id):
    return stages_by_id.get(rows[0]['match'].stage_id) if rows else None


def _is_table_section(rows, stages_by_id) -> bool:
    stage = _get_section_stage(rows, stages_by_id)
    return stage is not None and stage.type in TABLE_STAGE_TYPES


def _is_single_table(rows, stages_by_id, group_count: int) -> bool:
    stage = _get_section_stage(rows, stages_by_id)
    return stage.type == StageType.league or group_count < 2


def _get_group_title(index: int, group_count: int) -> str:
    if group_count == 1:
        return gettext('Table')

    return gettext('Group') + ' ' + _group_letter(index)


def _build_group(
    title,
    group_rounds,
    participants,
    slots_by_match_id,
    results_by_match_id,
) -> dict:
    matches = [row['match'] for round in group_rounds for row in round['rows']]

    return {
        'title': title,
        'rounds': group_rounds,
        'ranking_rows': build_ranking_rows(
            participants,
            matches,
            {
                match.id: slots_by_match_id.get(match.id, [])
                for match in matches
            },
            # Only results of completed matches count.
            select_counting_results(matches, results_by_match_id),
            stage_type=StageType.round_robin_groups,
        ),
    }


def _select_group_rounds(
    index, rounds, group_index_by_participant_id, slots_by_match_id
) -> list[dict]:
    def in_group(row) -> bool:
        return any(
            group_index_by_participant_id.get(participant_id) == index
            for participant_id in _participant_ids(row, slots_by_match_id)
        )

    return [
        {**round, 'rows': rows}
        for round in rounds
        if (rows := [row for row in round['rows'] if in_group(row)])
    ]


def _select_group_participants(
    index, group_index_by_participant_id, participants_by_id
) -> list:
    return [
        participants_by_id[participant_id]
        for participant_id, group_index in group_index_by_participant_id.items()
        if group_index == index and participant_id in participants_by_id
    ]


def _group_letter(index: int) -> str:
    letters = ''
    value = index
    while True:
        value, remainder = divmod(value, 26)
        letters = chr(ord('A') + remainder) + letters
        if value == 0:
            return letters
        value -= 1
