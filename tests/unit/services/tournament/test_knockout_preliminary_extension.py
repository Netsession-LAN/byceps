"""
The knockout preliminary round hooks into the core when its extension
module is imported: the stage builder offers it before a single or
double elimination main stage, with the choice to play it out or to
stop it early.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import extensions, stage_ranking
from byceps.services.tournament.engines import registry
from byceps.services.tournament.knockout_preliminary import extension
from byceps.services.tournament.knockout_preliminary.engine import (
    PlayUntilRemainingEngine,
)
from byceps.services.tournament.knockout_preliminary.planner_option import (
    describe,
    KNOCKOUT_PRELIMINARY_OPTION,
    PLAY_OUT,
    PLAY_OUT_WITH_THIRD_PLACE,
    STOP,
    to_settings,
)
from byceps.services.tournament.knockout_preliminary.ranker import (
    rank_knockout_preliminary,
)
from byceps.services.tournament.models import StageFamily, StageType
from byceps.services.tournament.stage_builder_options import (
    build_preliminary_option_settings,
    get_preliminary_options,
)
from byceps.services.tournament.stage_pairs import (
    get_preliminary_stage_types,
    is_stage_pair_allowed,
)


def test_extension_is_found():
    assert (
        'byceps.services.tournament.knockout_preliminary.extension'
        in extensions.find_extension_module_names()
    )


@pytest.mark.parametrize(
    'main_type', [StageType.single_elimination, StageType.double_elimination]
)
def test_offered_before_elimination_main_stages(main_type):
    assert extension.MAIN_STAGE_TYPES == [
        StageType.single_elimination,
        StageType.double_elimination,
    ]
    assert is_stage_pair_allowed(
        StageFamily.duel, StageType.single_elimination, main_type
    )
    assert StageType.single_elimination in get_preliminary_stage_types(
        StageFamily.duel
    )


@pytest.mark.parametrize(
    'main_type',
    [
        StageType.ffa_single_elimination,
        StageType.ffa_flatout2_single_elimination,
    ],
)
def test_not_offered_for_free_for_all(main_type):
    assert not is_stage_pair_allowed(
        StageFamily.ffa, StageType.single_elimination, main_type
    )
    assert StageType.single_elimination not in get_preliminary_stage_types(
        StageFamily.ffa
    )


def test_hooks_are_registered_once():
    assert get_preliminary_options(StageType.single_elimination) == [
        KNOCKOUT_PRELIMINARY_OPTION
    ]
    assert stage_ranking._rankers.count(rank_knockout_preliminary) == 1
    engine = registry.find_stage_engine(StageType.single_elimination)
    assert isinstance(engine, PlayUntilRemainingEngine)
    assert not isinstance(engine._engine, PlayUntilRemainingEngine)
    assert registry.CORE_ENGINES[StageType.single_elimination] is (
        engine._engine
    )


@pytest.mark.parametrize(
    ('value', 'expected'),
    [
        (
            PLAY_OUT_WITH_THIRD_PLACE,
            {'play_until_remaining': None, 'include_consolation_final': True},
        ),
        (
            PLAY_OUT,
            {'play_until_remaining': None, 'include_consolation_final': False},
        ),
        (
            STOP,
            {'play_until_remaining': 16, 'include_consolation_final': False},
        ),
    ],
)
def test_choice_becomes_stage_settings(value, expected):
    assert to_settings(value, 16) == expected


def test_default_plays_out_with_a_match_for_third_place():
    assert build_preliminary_option_settings(
        StageType.single_elimination, {}, 8
    ) == {'play_until_remaining': None, 'include_consolation_final': True}
    assert KNOCKOUT_PRELIMINARY_OPTION.default == PLAY_OUT_WITH_THIRD_PLACE


@pytest.mark.parametrize(
    ('value', 'match_count'),
    [(PLAY_OUT_WITH_THIRD_PLACE, 20), (PLAY_OUT, 19), (STOP, 12)],
)
def test_review_names_the_matches(value, match_count):
    preview = {
        'needs_preliminary': True,
        'participant_count': 20,
        'main_stage_size': 8,
    }

    assert f'{match_count} ' in describe(value, preview)


def test_review_is_silent_without_preliminary_round():
    assert describe(STOP, {'needs_preliminary': False}) is None


def test_field_offers_the_three_choices():
    field = KNOCKOUT_PRELIMINARY_OPTION.make_field()

    assert [choice[0] for choice in field.kwargs['choices']] == [
        PLAY_OUT_WITH_THIRD_PLACE,
        PLAY_OUT,
        STOP,
    ]
