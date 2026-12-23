"""
Every combination of a knockout preliminary round: N, N+1, 2N-1, 2N and
2N+1 players for a main stage of N (8 to 64), played out or stopped
early, before every main stage type. The best by the round they reached
advance; who is left when it stops advances, ordered by seed. A free-
for-all main stage cannot follow it.

By default, only the short version runs (main stages of 8 and 16); all
combinations run with `-m tournament_matrix`.

The preliminary round of a combination is played once and shared by
its main stage types (a module-wide cache): the main stage planned with
it, and one stage of every other type that takes its qualifiers.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    generation_participants,
    match_generation,
    stage_builder_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatchResult,
    DbTournamentStage,
)
from byceps.services.tournament.knockout_preliminary.planner_option import (
    OPTION_NAME,
    PLAY_OUT_WITH_THIRD_PLACE,
    STOP,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    StageBuilderStructure,
    StageFamily,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.stage_pairs import is_stage_pair_allowed

from .knockout_preliminary_helpers import (
    make_players,
    plan_knockout_tournament,
    play_preliminary,
    stage_participant_ids,
    start_preliminary,
)
from .service_test_helpers import (
    _create_stage,
    _create_tournament,
    _matches_with_slots,
    NO_STAGE_TIMING,
)


SIZES = [8, 16, 32, 64]
SHORT_SIZES = frozenset({8, 16})
MODES = [PLAY_OUT_WITH_THIRD_PLACE, STOP]
COUNT_NAMES = ['N', 'N+1', '2N-1', '2N', '2N+1']

# main stage type -> (stage type, settings besides the qualifiers)
MAIN_STAGES = {
    'single_elimination': (StageType.single_elimination, {}),
    'double_elimination_single_grand_final': (
        StageType.double_elimination,
        {'grand_final': 'single'},
    ),
    'double_elimination_double_grand_final': (
        StageType.double_elimination,
        {'grand_final': 'double'},
    ),
    'round_robin_groups': (StageType.round_robin_groups, {'group_size': 4}),
    'league': (StageType.league, {}),
    'swiss': (StageType.swiss, {'round_count': 3}),
}

FFA_MAIN_TYPES = [
    StageType.ffa_single_elimination,
    StageType.ffa_flatout2_single_elimination,
]

_PLAYED: dict[tuple, dict] = {}


def _count(size: int, count_name: str) -> int:
    return {
        'N': size,
        'N+1': size + 1,
        '2N-1': 2 * size - 1,
        '2N': 2 * size,
        '2N+1': 2 * size + 1,
    }[count_name]


def _played_preliminary(
    party, admin_user, make_user, make_ticket_category, key
) -> dict:
    if key not in _PLAYED:
        size, count_name, mode = key
        players = make_players(make_user, _count(size, count_name))
        setup = plan_knockout_tournament(
            party,
            admin_user,
            players,
            make_ticket_category,
            main_size=size,
            mode=mode,
        )
        needed = len(players) > size
        # Stages can only be added before the tournament starts.
        main_stages = {
            main_name: _add_main_stage(
                party, admin_user, setup, main_name, size
            )
            for main_name in MAIN_STAGES
            if main_name != 'single_elimination'
        }
        main_stages['single_elimination'] = setup.main
        if needed:
            start_preliminary(party, admin_user, setup)
            play_preliminary(party, admin_user, setup)
        _PLAYED[key] = {
            'setup': setup,
            'needed': needed,
            'main_stages': main_stages,
        }
    return _PLAYED[key]


def _matrix():
    return [
        pytest.param(
            size,
            count_name,
            mode,
            main_name,
            id=f'{size}-{count_name}-{mode}-{main_name}',
            marks=_matrix_marks(size),
        )
        for size in SIZES
        for count_name in COUNT_NAMES
        for mode in MODES
        for main_name in MAIN_STAGES
    ]


def _matrix_marks(size: int) -> list[pytest.MarkDecorator]:
    """Mark every combination as part of the matrix; the small main
    stages also as its short version, which runs by default (see
    `conftest`)."""
    marks = [pytest.mark.tournament_matrix]
    if size in SHORT_SIZES:
        marks.append(pytest.mark.tournament_matrix_short)
    return marks


@pytest.mark.parametrize(('size', 'count_name', 'mode', 'main_name'), _matrix())
def test_main_stage_gets_the_best_of_the_preliminary_round(
    admin_app,
    party,
    admin_user,
    make_user,
    make_ticket_category,
    size,
    count_name,
    mode,
    main_name,
):
    played = _played_preliminary(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        (size, count_name, mode),
    )
    setup = played['setup']

    if not played['needed']:
        _assert_preliminary_skipped(
            party, admin_user, setup, played['main_stages'][main_name]
        )
        return

    preliminary_matches = _preliminary_matches(party, setup)
    _assert_preliminary_shape(preliminary_matches, setup, size, mode)
    qualifier_ids = _qualifier_ids(party, setup)
    _assert_best_advance(preliminary_matches, qualifier_ids, size, mode, setup)

    stage = played['main_stages'][main_name]
    if stage is not setup.main:
        assert match_generation.generate_stage_matches(
            party.id, setup.tournament.id, stage.id, admin_user
        ).is_ok()
    assert stage_participant_ids(party, setup, stage.id) == set(qualifier_ids)


def _assert_preliminary_skipped(party, admin_user, setup, stage):
    """Everybody fits into the planned main stage: no preliminary
    matches. A stage of its own that takes the qualifiers of the
    preliminary round is not generated without them."""
    assert not _preliminary_matches(party, setup)
    if stage is not setup.main:
        assert match_generation.generate_stage_matches(
            party.id, setup.tournament.id, stage.id, admin_user
        ).is_err()
        return

    assert match_generation.generate_stage_matches(
        party.id, setup.tournament.id, setup.main.id, admin_user
    ).is_ok()
    assert stage_participant_ids(party, setup, setup.main.id) == set(
        setup.seeds
    )


def _preliminary_matches(party, setup) -> list:
    matches, slots_by_match_id = _matches_with_slots(
        party.id, setup.tournament.id
    )
    return [
        (match, slots_by_match_id[match.id])
        for match in matches
        if match.stage_id == setup.preliminary.id
    ]


def _played(preliminary_matches) -> list:
    return [
        (match, slots)
        for match, slots in preliminary_matches
        if sum(1 for slot in slots if slot.participant_id) == 2
    ]


def _assert_preliminary_shape(preliminary_matches, setup, size, mode):
    count = len(setup.seeds)
    played = _played(preliminary_matches)
    third_place = [
        match
        for match, slots in preliminary_matches
        if all(slot.source_outcome.value == 'loser' for slot in slots)
    ]
    assert all(m.state.value == 'completed' for m, _ in preliminary_matches)
    if mode == STOP:
        assert len(played) == count - size
        assert not third_place
    else:
        assert len(played) == count  # with the match for third place
        assert len(third_place) == 1


def _qualifier_ids(party, setup) -> list:
    qualifiers = generation_participants.get_stage_generation_participants(
        party.id, setup.tournament.id, setup.main.id
    ).unwrap()
    return [qualifier.id for qualifier in qualifiers]


def _lost_in_round(preliminary_matches) -> dict:
    lost = {}
    for match, slots in _played(preliminary_matches):
        if all(slot.source_outcome.value == 'loser' for slot in slots):
            continue
        winner_slot = _winner_slot(match)
        for slot in slots:
            if slot.slot_no != winner_slot:
                lost[slot.participant_id] = match.round_no
    return lost


def _winner_slot(match):
    return db.session.scalar(
        select(DbTournamentMatchResult.winner_slot).filter_by(match_id=match.id)
    )


def _assert_best_advance(preliminary_matches, qualifier_ids, size, mode, setup):
    assert len(qualifier_ids) == size
    assert len(set(qualifier_ids)) == size
    lost = _lost_in_round(preliminary_matches)
    reached = {pid: lost.get(pid, 1_000) for pid in setup.seeds}
    others = set(setup.seeds) - set(qualifier_ids)
    assert min(reached[pid] for pid in qualifier_ids) >= max(
        reached[pid] for pid in others
    )
    if mode == STOP:
        # Who is left advances, ordered by seed.
        assert set(qualifier_ids) == set(setup.seeds) - set(lost)
        assert qualifier_ids == sorted(
            qualifier_ids, key=lambda pid: setup.seeds[pid]
        )
    else:
        # The best four are the semifinalists, the winner is first.
        final_round = max(lost.values())
        semifinalists = {
            slot.participant_id
            for match, slots in _played(preliminary_matches)
            if match.round_no == final_round - 1
            for slot in slots
        }
        assert set(qualifier_ids[:4]) == semifinalists
        assert qualifier_ids[0] not in lost


def _add_main_stage(party, admin_user, setup, main_name, size):
    stage_type, settings = MAIN_STAGES[main_name]
    return _create_stage(
        party.id,
        setup.tournament.id,
        admin_user,
        stage_type,
        main_name,
        {
            **settings,
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(setup.preliminary.id)],
            'qualifier_selection_mode': 'per_stage',
            'qualifier_top_n': size,
        },
    )


@pytest.mark.parametrize('main_type', FFA_MAIN_TYPES)
@pytest.mark.parametrize('mode', MODES)
@pytest.mark.parametrize('size', SIZES)
def test_free_for_all_main_stage_cannot_follow(
    admin_app, party, admin_user, size, mode, main_type
):
    tournament = _create_tournament(
        party.id,
        admin_user,
        'tournament-ko-ffa-',
        title='KO FFA',
        mode=TournamentMode.ffa,
        registration_mode=RegistrationMode.solo,
    )

    result = stage_builder_service.build_stage_builder_plan(
        party.id,
        tournament.id,
        StageBuilderStructure(
            main_stage_type=main_type,
            main_stage_size=size,
            max_players_per_match=4,
            preliminary_type=StageType.single_elimination,
            preliminary_options={OPTION_NAME: mode},
        ),
        NO_STAGE_TIMING,
        admin_user,
    )

    assert result.is_err()
    assert not is_stage_pair_allowed(
        StageFamily.ffa, StageType.single_elimination, main_type
    )
    assert not db.session.scalars(
        select(DbTournamentStage).filter_by(tournament_id=tournament.id)
    ).all()
