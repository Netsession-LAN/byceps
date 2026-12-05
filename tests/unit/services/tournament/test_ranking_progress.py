"""
The free-for-all ranking follows the progress through stages and rounds,
also for FlatOut 2; only drawn participants get a
place.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from types import SimpleNamespace as NS

from byceps.services.tournament.blueprints.site.ranking_helpers import (
    build_ffa_ranking_rows,
)
from byceps.services.tournament.blueprints.site.ranking_progress import (
    order_ffa_rows_by_progress,
    PlayedMatches,
)
from byceps.services.tournament.blueprints.site.tournament_ranking import (
    _build_ranking_rows,
    _split_drawn,
)
from byceps.services.tournament.models import StageType


POINTS_BY_PLACE = {1: 10, 2: 6, 3: 3, 4: 1}


class Draw:
    def __init__(self):
        self.stages = []
        self.matches = []
        self.slots = {}
        self.results = {}

    def stage(self, stage_id, stage_type, order_no):
        self.stages.append(
            NS(id=stage_id, type=stage_type, order_no=order_no, settings={})
        )

    def match(self, stage_id, round_no, *ordered_participant_ids):
        """Record a match; participants are given in finishing order."""
        match_id = f'm{len(self.matches) + 1}'
        self.matches.append(
            NS(id=match_id, stage_id=stage_id, round_no=round_no)
        )
        self.slots[match_id] = [
            NS(slot_no=no, participant_id=pid)
            for no, pid in enumerate(ordered_participant_ids, start=1)
        ]
        count = len(ordered_participant_ids)
        self.results[match_id] = NS(
            winner_slot=1,
            score={'slots': {str(no): '0' for no in range(1, count + 1)}},
            ranking={
                'placements': {str(no): no for no in range(1, count + 1)},
                'points': {
                    str(no): POINTS_BY_PLACE.get(no, 0)
                    for no in range(1, count + 1)
                },
            },
        )

    def ranks(self, participant_ids):
        participants = [_participant(pid) for pid in participant_ids]
        rows = build_ffa_ranking_rows(
            participants,
            self.matches,
            self.slots,
            self.results,
            {stage.id: stage for stage in self.stages},
        )
        rows = order_ffa_rows_by_progress(
            rows,
            PlayedMatches(
                stages=self.stages,
                matches=self.matches,
                slots_by_match_id=self.slots,
                results_by_match_id=self.results,
            ),
        )
        return [(row['participant'].id, row['rank']) for row in rows]

    def ranks_as_tournament(self, participant_ids):
        """Rank as the ranking page does, by the types of the stages."""
        rows = _build_ranking_rows(
            [_participant(pid) for pid in participant_ids],
            self.stages,
            self.matches,
            self.slots,
            self.results,
        )
        return [(row['participant'].id, row['rank']) for row in rows]


def _participant(participant_id):
    return NS(id=participant_id, name=participant_id, seed=None)


def test_final_of_an_elimination_stage_orders_the_front():
    draw = Draw()
    draw.stage('s', StageType.ffa_single_elimination, 1)
    draw.match('s', 1, 'a', 'b', 'c', 'd')
    draw.match('s', 1, 'e', 'f', 'g', 'h')
    draw.match('s', 2, 'f', 'e', 'b', 'a')

    ranks = draw.ranks('abcdefgh')

    assert ranks == [
        ('f', 1),
        ('e', 2),
        ('b', 3),
        ('a', 4),
        ('c', 5),
        ('g', 5),
        ('d', 7),
        ('h', 7),
    ]


def test_last_stage_orders_the_front_earlier_stages_the_rest():
    draw = Draw()
    draw.stage('q', StageType.ffa_simple, 1)
    draw.stage('f', StageType.ffa_simple, 2)
    draw.match('q', 1, 'a', 'b', 'c', 'd')
    draw.match('q', 1, 'e', 'f', 'g', 'h')
    draw.match('f', 1, 'b', 'f', 'a', 'e')

    ranks = draw.ranks('abcdefgh')

    assert ranks[0] == ('b', 1)
    assert [pid for pid, _ in ranks[:4]] == ['b', 'f', 'a', 'e']
    assert ranks[4:] == [('c', 5), ('g', 5), ('d', 7), ('h', 7)]


def test_single_points_stage_keeps_the_points_order():
    draw = Draw()
    draw.stage('s', StageType.ffa_simple, 1)
    draw.match('s', 1, 'a', 'b', 'c')
    draw.match('s', 2, 'c', 'b', 'a')

    ranks = draw.ranks('abc')

    # a: 10 + 3, b: 6 + 6, c: 3 + 10 -> a and c share the lead
    assert ranks == [('a', 1), ('c', 1), ('b', 3)]


def test_only_drawn_participants_are_ranked():
    participants = [_participant(pid) for pid in 'abc']
    slots = {'m1': [NS(participant_id='a'), NS(participant_id='b')]}

    drawn, not_entered = _split_drawn(participants, slots)

    assert [p.id for p in drawn] == ['a', 'b']
    assert [p.id for p in not_entered] == ['c']


def test_flatout2_final_orders_the_front():
    draw = Draw()
    draw.stage('q', StageType.ffa_flatout2_single_elimination, 1)
    draw.stage('f', StageType.ffa_flatout2_single_elimination, 2)
    draw.match('q', 1, 'a', 'b', 'c', 'd', 'e')
    draw.match('q', 1, 'f', 'g', 'h', 'i', 'j')
    draw.match('f', 1, 'c', 'a', 'g', 'f', 'b', 'h')

    ranks = draw.ranks_as_tournament('abcdefghij')

    assert ranks == [
        ('c', 1),
        ('a', 2),
        ('g', 3),
        ('f', 4),
        ('b', 5),
        ('h', 6),
        ('d', 7),
        ('i', 7),
        ('e', 9),
        ('j', 9),
    ]


def test_single_flatout2_stage_keeps_the_order_by_wins_and_placement():
    draw = Draw()
    draw.stage('s', StageType.ffa_flatout2_single_elimination, 1)
    draw.match('s', 1, 'a', 'b', 'c')
    draw.match('s', 1, 'd', 'e', 'f')

    ranks = draw.ranks_as_tournament('abcdef')

    assert ranks == [
        ('a', 1),
        ('d', 1),
        ('b', 3),
        ('e', 3),
        ('c', 5),
        ('f', 5),
    ]
