"""
Extension points of the tournament core: wrapping a stage engine,
ranking a stage, and labelling a bracket that ends before its final.
Without an extension, everything is as before.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from types import SimpleNamespace as NS
from uuid import uuid4

import pytest

from byceps.services.tournament import extensions, stage_ranking
from byceps.services.tournament.blueprints.site import (
    preliminary_ranking_order,
)
from byceps.services.tournament.blueprints.site.bracket_helpers import (
    build_bracket_data,
)
from byceps.services.tournament.blueprints.site.single_elimination_rendering import (
    build_single_elimination_match_labels,
)
from byceps.services.tournament.engines import registry
from byceps.services.tournament.models import StageType, TournamentMode
from byceps.util.result import Err, Ok


@pytest.fixture(autouse=True)
def _extensions_loaded():
    """Load the extensions before a test patches a list of hooks, so
    that they do not add to it."""
    extensions.load_extensions()


class _Outcome:
    def __init__(self, value: str) -> None:
        self.value = value


def test_core_engines_are_kept_when_an_engine_is_wrapped(monkeypatch):
    monkeypatch.setattr(registry, '_ENGINES', dict(registry._ENGINES))
    core_engine = registry.CORE_ENGINES[StageType.swiss]

    registry.wrap_stage_engine(
        StageType.swiss, lambda engine: NS(wrapped=engine, mode=engine.mode)
    )

    wrapped = registry.find_stage_engine(StageType.swiss)
    assert wrapped.wrapped is core_engine
    assert registry.CORE_ENGINES[StageType.swiss] is core_engine


def test_every_core_engine_is_found():
    for stage_type, engine in registry.CORE_ENGINES.items():
        assert engine.mode in set(TournamentMode)
        assert registry.find_stage_engine(stage_type) is not None


def test_without_rankers_the_core_ranks(monkeypatch):
    monkeypatch.setattr(stage_ranking, '_rankers', [])

    assert stage_ranking.rank_by_extension(uuid4(), uuid4()) is None


def test_first_ranker_that_knows_the_stage_ranks_it(monkeypatch):
    stage = NS(id=uuid4())
    monkeypatch.setattr(stage_ranking, '_rankers', [])
    monkeypatch.setattr(
        stage_ranking,
        'db',
        NS(session=NS(get=lambda model, stage_id: stage)),
    )

    stage_ranking.register_stage_ranker(lambda db_stage, tournament_id: None)
    stage_ranking.register_stage_ranker(
        lambda db_stage, tournament_id: Ok(['b', 'a'])
    )

    assert stage_ranking.rank_by_extension(stage.id, uuid4()) == Ok(['b', 'a'])
    assert stage_ranking.get_ranked_participant_ids_for_stage(
        stage.id, uuid4()
    ) == Ok(['b', 'a'])


def test_ranker_for_an_unknown_stage_is_not_asked(monkeypatch):
    monkeypatch.setattr(stage_ranking, '_rankers', [])
    monkeypatch.setattr(
        stage_ranking, 'db', NS(session=NS(get=lambda model, stage_id: None))
    )
    stage_ranking.register_stage_ranker(
        lambda db_stage, tournament_id: pytest.fail('asked')
    )

    assert stage_ranking.rank_by_extension(uuid4(), uuid4()) is None


def test_ranker_is_registered_once(monkeypatch):
    monkeypatch.setattr(stage_ranking, '_rankers', [])

    def ranker(db_stage, tournament_id):
        return None

    stage_ranking.register_stage_ranker(ranker)
    stage_ranking.register_stage_ranker(ranker)

    assert stage_ranking._rankers == [ranker]


def _rows(*ids):
    return [
        {'rank': rank, 'participant': NS(id=pid)}
        for rank, pid in enumerate(ids, start=1)
    ]


@pytest.mark.parametrize('ranking', [None, Err('is not fully completed yet.')])
def test_rows_keep_their_order_without_extension_ranking(monkeypatch, ranking):
    monkeypatch.setattr(
        preliminary_ranking_order,
        'rank_by_extension',
        lambda stage_id, tournament_id: ranking,
    )
    rows = _rows('a', 'b')

    assert (
        preliminary_ranking_order.order_rows_as_ranked_by_extension(
            NS(id=1, tournament_id=2), rows
        )
        is rows
    )
    assert (
        preliminary_ranking_order.order_rows_as_ranked_by_extension(None, rows)
        is rows
    )


def test_rows_follow_the_extension_ranking(monkeypatch):
    monkeypatch.setattr(
        preliminary_ranking_order,
        'rank_by_extension',
        lambda stage_id, tournament_id: Ok(['c', 'a']),
    )

    rows = preliminary_ranking_order.order_rows_as_ranked_by_extension(
        NS(id=1, tournament_id=2), _rows('a', 'b', 'c')
    )

    assert [(row['rank'], row['participant'].id) for row in rows] == [
        (1, 'c'),
        (2, 'a'),
        (3, 'b'),
    ]


def _match(round_no, match_no):
    return NS(id=uuid4(), round_no=round_no, match_no=match_no, state='pending')


def test_full_bracket_has_final_semis_and_third_place():
    semi1, semi2 = _match(1, 1), _match(1, 2)
    final, third = _match(2, 3), _match(2, 4)
    incoming = {
        final.id: [(semi1.id, 'winner'), (semi2.id, 'winner')],
        third.id: [(semi1.id, 'loser'), (semi2.id, 'loser')],
    }

    labels = build_single_elimination_match_labels(
        [semi1, semi2, final, third], incoming
    )

    assert labels[final.id] == 'Final'
    assert labels[third.id] == 'Consolation Final'
    assert labels[semi1.id] == 'Semi #1'
    assert labels[semi2.id] == 'Semi #2'


def test_bracket_that_ends_before_its_final_has_plain_labels():
    first_round = [_match(1, no) for no in range(1, 5)]
    second_round = [_match(2, 5), _match(2, 6)]
    incoming = {
        second_round[0].id: [(first_round[0].id, 'winner')],
        second_round[1].id: [(first_round[2].id, 'winner')],
    }

    labels = build_single_elimination_match_labels(
        first_round + second_round, incoming
    )

    assert set(labels.values()) == {f'M #{no}' for no in range(1, 7)}


def _slot(match, slot_no, outcome):
    return NS(
        id=uuid4(),
        match_id=match.id,
        slot_no=slot_no,
        participant_id=None,
        source_match_slot_id=None,
        source_outcome=_Outcome(outcome),
    )


def test_only_a_round_with_one_deciding_match_is_a_final():
    matches = [_match(1, 1), _match(1, 2), _match(2, 3), _match(2, 4)]
    slots = {
        matches[0].id: [
            _slot(matches[0], 1, 'none'),
            _slot(matches[0], 2, 'none'),
        ],
        matches[1].id: [
            _slot(matches[1], 1, 'none'),
            _slot(matches[1], 2, 'none'),
        ],
        matches[2].id: [
            _slot(matches[2], 1, 'winner'),
            _slot(matches[2], 2, 'winner'),
        ],
        matches[3].id: [
            _slot(matches[3], 1, 'loser'),
            _slot(matches[3], 2, 'loser'),
        ],
    }

    rounds = build_bracket_data(matches, slots, {})

    assert [round_['is_final'] for round_ in rounds] == [False, True]
