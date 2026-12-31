"""
The stages of a tournament as a chain read forwards.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from uuid import uuid4

from byceps.services.tournament.models import (
    Stage,
    StageID,
    StageStatus,
    StageType,
    TournamentID,
)
from byceps.services.tournament.stage_chain import build_stage_chain


TOURNAMENT_ID = TournamentID(uuid4())

SE = StageType.single_elimination
RRG = StageType.round_robin_groups
FLATOUT2 = StageType.ffa_flatout2_single_elimination


def _stage(order_no, stage_type, settings=None) -> Stage:
    return Stage(
        id=StageID(uuid4()),
        tournament_id=TOURNAMENT_ID,
        order_no=order_no,
        type=stage_type,
        name=f'Stage {order_no}',
        settings=settings or {},
        status=StageStatus.draft,
    )


def _taking_best_of(order_no, stage_type, *sources, **settings) -> Stage:
    return _stage(
        order_no,
        stage_type,
        {
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(stage.id) for stage in sources],
            **settings,
        },
    )


def test_one_stage():
    stage = _stage(1, SE)

    [card] = build_stage_chain([stage])

    assert card.stage == stage
    assert card.sources == []
    assert card.targets == []
    assert card.is_connected


def test_preliminary_round_and_main_stage():
    groups = _stage(1, RRG)
    main = _taking_best_of(
        2, SE, groups, qualifier_top_n=2, qualifier_selection_mode='per_group'
    )

    groups_card, main_card = build_stage_chain([main, groups])

    assert groups_card.stage == groups
    [link] = groups_card.targets
    assert link.target == main
    assert link.top_n == 2
    assert link.per_group
    assert link.is_adjustable
    assert main_card.sources == [groups]
    assert main_card.targets == []


def test_two_preliminary_rounds_into_one_main_stage():
    first = _stage(1, SE)
    second = _stage(2, SE)
    main = _taking_best_of(3, SE, first, second, qualifier_top_n=4)

    cards = build_stage_chain([first, second, main])

    assert [card.targets[0].target for card in cards[:2]] == [main, main]
    assert [link.top_n for card in cards[:2] for link in card.targets] == [4, 4]
    assert not cards[0].targets[0].per_group
    assert cards[2].sources == [first, second]
    assert all(card.is_connected for card in cards)


def test_stage_without_a_link_is_not_connected():
    first = _stage(1, SE)
    main = _taking_best_of(2, SE, first)
    loose = _stage(3, StageType.league)

    cards = build_stage_chain([first, main, loose])

    assert [card.is_connected for card in cards] == [True, True, False]


def test_old_chain_with_three_levels_is_shown():
    first = _stage(1, SE)
    second = _taking_best_of(2, SE, first)
    third = _taking_best_of(3, SE, second)

    cards = build_stage_chain([first, second, third])

    assert [card.sources for card in cards] == [[], [first], [second]]
    assert [[link.target for link in card.targets] for card in cards] == [
        [second],
        [third],
        [],
    ]


def test_automatic_count_of_the_stage_builder():
    preliminary = _stage(1, StageType.swiss)
    main = _taking_best_of(
        2, SE, preliminary, qualifier_top_n=1, builder_auto_qualifier_count=True
    )

    [link] = build_stage_chain([preliminary, main])[0].targets

    assert link.top_n is None
    assert link.is_adjustable


def test_split_preliminary_round_holds_its_group_stages():
    group_a = _stage(2, RRG)
    group_b = _stage(3, RRG)
    overview = _stage(
        1,
        RRG,
        {
            'builder_role': 'preliminary',
            'builder_materialized_group_stage_ids': [
                str(group_a.id),
                str(group_b.id),
            ],
        },
    )
    main = _taking_best_of(
        4,
        SE,
        group_a,
        group_b,
        qualifier_top_n=2,
        builder_role='main',
        builder_materialized_group_stage_ids=[str(group_a.id), str(group_b.id)],
    )

    cards = build_stage_chain([overview, group_a, group_b, main])

    assert [card.stage for card in cards] == [overview, main]
    assert cards[0].children == [group_a, group_b]
    [link] = cards[0].targets
    assert link.target == main
    assert link.per_group
    assert cards[1].sources == [overview]
    assert cards[1].children == []


def test_best_of_each_match_cannot_be_adjusted():
    rounds = _stage(1, FLATOUT2)
    final = _stage(
        2,
        FLATOUT2,
        {
            'participant_source_mode': 'stage_match_qualifiers',
            'qualifier_source_stage_ids': [str(rounds.id)],
            'qualifier_top_n_per_match': 3,
        },
    )

    [link] = build_stage_chain([rounds, final])[0].targets

    assert link.per_match
    assert link.top_n == 3
    assert not link.is_adjustable


def test_invalid_count_counts_as_one():
    first = _stage(1, SE)
    main = _taking_best_of(2, SE, first, qualifier_top_n='many')

    [link] = build_stage_chain([first, main])[0].targets

    assert link.top_n == 1
