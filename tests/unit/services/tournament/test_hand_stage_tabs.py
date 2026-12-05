"""
Which stages are shown one per tab, and which tab is shown first.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from types import SimpleNamespace
from uuid import uuid4

from byceps.services.tournament.blueprints.site.hand_stage_tabs import (
    build_hand_stage_tabs,
    get_hand_tab_stages,
    select_hand_stage_tab,
)
from byceps.services.tournament.models import MatchState, StageType


def _stage(order_no, type_=StageType.single_elimination, settings=None):
    return SimpleNamespace(
        id=uuid4(),
        name=f'Stage {order_no}',
        order_no=order_no,
        type=type_,
        settings=settings or {},
    )


def _match(stage, state):
    return SimpleNamespace(stage_id=stage.id, state=state)


def test_several_elimination_stages_by_hand_are_shown_in_order():
    first, second = _stage(1), _stage(2, StageType.double_elimination)

    assert get_hand_tab_stages([second, first]) == [first, second]


def test_one_stage_is_shown_as_before():
    assert get_hand_tab_stages([_stage(1)]) == []


def test_stage_builder_tournaments_are_shown_as_before():
    builder_main = _stage(2, settings={'builder_kind': 'stage_builder_v1'})

    assert get_hand_tab_stages([_stage(1), builder_main]) == []


def test_tournaments_with_other_stage_types_are_shown_as_before():
    groups = _stage(1, StageType.round_robin_groups)

    assert get_hand_tab_stages([groups, _stage(2)]) == []


def _tabs(*stages):
    return build_hand_stage_tabs(stages, [[] for _ in stages])


def test_requested_tab_wins():
    first, second = _stage(1), _stage(2)
    tabs = _tabs(first, second)

    selected = select_hand_stage_tab(tabs, str(second.id), [])

    assert selected['key'] == str(second.id)


def test_first_stage_in_play_is_shown_first():
    first, second, final = _stage(1), _stage(2), _stage(3)
    matches = [
        _match(first, MatchState.completed),
        _match(second, MatchState.ready),
    ]

    selected = select_hand_stage_tab(
        _tabs(first, second, final), 'unknown', matches
    )

    assert selected['key'] == str(second.id)


def test_last_played_stage_is_shown_when_all_are_played():
    first, final = _stage(1), _stage(2)
    matches = [
        _match(first, MatchState.completed),
        _match(final, MatchState.completed),
    ]

    selected = select_hand_stage_tab(_tabs(first, final), None, matches)

    assert selected['key'] == str(final.id)


def test_first_stage_is_shown_before_the_draw():
    first, final = _stage(1), _stage(2)

    selected = select_hand_stage_tab(_tabs(first, final), None, [])

    assert selected['key'] == str(first.id)
