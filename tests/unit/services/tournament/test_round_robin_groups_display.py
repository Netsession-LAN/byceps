"""
Groups of a round robin groups stage on the bracket page.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from types import SimpleNamespace

import pytest

from byceps.services.tournament.blueprints.site.round_robin_groups_display import (
    _assign_groups,
    _group_letter,
    add_round_robin_groups,
)
from byceps.services.tournament.models import MatchState, StageType


def _row(match_no, *participant_ids, state=MatchState.completed):
    match = SimpleNamespace(
        id=f'm{match_no}', match_no=match_no, stage_id='s', state=state
    )
    slots = [
        SimpleNamespace(slot_no=index, participant_id=participant_id)
        for index, participant_id in enumerate(participant_ids, start=1)
    ]
    return {'match': match}, slots


def _rows_and_slots(*specs, state=MatchState.completed):
    rows, slots_by_match_id = [], {}
    for spec in specs:
        row, slots = _row(*spec, state=state)
        rows.append(row)
        slots_by_match_id[row['match'].id] = slots
    return rows, slots_by_match_id


def test_participants_who_meet_share_a_group():
    rows, slots = _rows_and_slots(
        (1, 'a', 'b'),
        (2, 'c', 'd'),
        (3, 'a', 'e'),  # e joins a's group
        (4, 'd', None),  # bye
        (5, 'b', 'e'),
    )

    groups = _assign_groups(rows, slots)

    assert groups == {'a': 0, 'b': 0, 'e': 0, 'c': 1, 'd': 1}


def test_groups_are_numbered_by_first_match():
    rows, slots = _rows_and_slots((2, 'x', 'y'), (1, 'p', 'q'))

    groups = _assign_groups(rows, slots)

    assert groups['p'] == 0
    assert groups['x'] == 1


@pytest.mark.parametrize(
    ('index', 'expected'), [(0, 'A'), (1, 'B'), (25, 'Z'), (26, 'AA')]
)
def test_group_letters(index, expected):
    assert _group_letter(index) == expected


def test_other_stage_types_are_left_alone():
    rows, slots = _rows_and_slots((1, 'a', 'b'), (2, 'c', 'd'))
    sections = [{'rounds': [{'rows': rows}]}]
    stages_by_id = {'s': SimpleNamespace(type=StageType.swiss)}

    add_round_robin_groups(sections, stages_by_id, slots, {}, {})

    assert 'groups' not in sections[0]


def test_a_league_has_one_table(app):
    # The league shows the same points table as a group.
    rows, slots = _rows_and_slots((1, 'a', 'b'), (2, 'c', 'd'))
    sections = [{'rounds': [{'rows': rows}]}]
    stages_by_id = {'s': SimpleNamespace(type=StageType.league)}
    participants_by_id = {
        pid: SimpleNamespace(id=pid, name=pid, seed=None) for pid in 'abcd'
    }
    results = {'m1': SimpleNamespace(winner_slot=1, score={})}

    with app.test_request_context():
        add_round_robin_groups(
            sections, stages_by_id, slots, results, participants_by_id
        )

    [table] = sections[0]['groups']
    assert table['title'] == 'Table'
    assert [row['participant'].id for row in table['ranking_rows']][0] == 'a'
    assert len(table['rounds'][0]['rows']) == 2


@pytest.mark.parametrize(
    'state', [MatchState.pending_confirmation, MatchState.needs_admin_review]
)
def test_a_result_counts_only_once_the_match_is_completed(app, state):
    # A result waiting for confirmation or review is not counted.
    first, first_slots = _row(1, 'a', 'b')
    second, second_slots = _row(2, 'a', 'b', state=state)
    slots = {'m1': first_slots, 'm2': second_slots}
    sections = [{'rounds': [{'rows': [first, second]}]}]
    stages_by_id = {'s': SimpleNamespace(type=StageType.round_robin_groups)}
    participants_by_id = {
        pid: SimpleNamespace(id=pid, name=pid, seed=None) for pid in 'ab'
    }
    results = {
        'm1': SimpleNamespace(winner_slot=1, score={}),
        'm2': SimpleNamespace(winner_slot=2, score={}),
    }

    with app.test_request_context():
        add_round_robin_groups(
            sections, stages_by_id, slots, results, participants_by_id
        )

    [group] = sections[0]['groups']
    wins = {row['participant'].id: row['wins'] for row in group['ranking_rows']}
    assert wins == {'a': 1, 'b': 0}
