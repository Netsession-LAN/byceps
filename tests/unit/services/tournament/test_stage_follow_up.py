"""
A group stage needs a following stage before the tournament starts.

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
from byceps.services.tournament.stage_follow_up import (
    find_group_stage_without_follow_up,
)


TOURNAMENT_ID = TournamentID(uuid4())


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


def _taking_best_of(order_no, stage_type, *sources) -> Stage:
    return _stage(
        order_no,
        stage_type,
        {
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(s.id) for s in sources],
        },
    )


def test_group_stage_alone_has_no_follow_up():
    groups = _stage(1, StageType.round_robin_groups)

    assert find_group_stage_without_follow_up([groups]) == groups


def test_group_stage_with_main_stage():
    groups = _stage(1, StageType.round_robin_groups)
    main = _taking_best_of(2, StageType.single_elimination, groups)

    assert find_group_stage_without_follow_up([groups, main]) is None


def test_two_group_stages_one_without_follow_up():
    first = _stage(1, StageType.round_robin_groups)
    second = _stage(2, StageType.round_robin_groups)
    main = _taking_best_of(3, StageType.single_elimination, first)

    assert find_group_stage_without_follow_up([first, second, main]) == second


def test_other_stage_types_alone_need_no_follow_up():
    stages = [
        _stage(1, stage_type)
        for stage_type in (
            StageType.single_elimination,
            StageType.double_elimination,
            StageType.league,
            StageType.swiss,
            StageType.ffa_simple,
        )
    ]

    assert find_group_stage_without_follow_up(stages) is None


def test_split_groups_of_the_stage_builder():
    container = _stage(
        1,
        StageType.round_robin_groups,
        {'builder_materialized_group_stage_ids': ['x']},
    )
    group = _stage(
        2,
        StageType.round_robin_groups,
        {'builder_preliminary_stage_id': str(container.id)},
    )
    main = _taking_best_of(3, StageType.single_elimination, group)

    assert find_group_stage_without_follow_up([container, group, main]) is None
