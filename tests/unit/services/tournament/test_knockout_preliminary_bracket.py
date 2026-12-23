"""
The knockout preliminary round: the bracket is cut where as many are
left as advance, and the best by the round they reached advance – in
a bracket with byes, too.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta
from uuid import uuid4

import pytest

from byceps.services.tournament.engines.implementations import (
    get_single_elimination_engine,
)
from byceps.services.tournament.knockout_preliminary.bracket_cut import (
    count_played_matches,
    get_bracket_size,
    get_last_round_no,
)
from byceps.services.tournament.knockout_preliminary.engine import (
    PlayUntilRemainingEngine,
)
from byceps.services.tournament.knockout_preliminary.round_ranking import (
    get_winner_id,
    rank_by_round_reached,
    RankedMatch,
    RankedParticipant,
)
from byceps.services.tournament.knockout_preliminary.settings import (
    is_knockout_preliminary,
    parse_play_until_remaining,
    PLAY_UNTIL_REMAINING_KEY,
)
from byceps.services.tournament.models import Stage, StageStatus, StageType
from byceps.util.result import Ok


ENGINE = PlayUntilRemainingEngine(get_single_elimination_engine())
STARTED_AT = datetime(2026, 12, 24, 10, 0)


def _stage(**settings) -> Stage:
    return Stage(
        id=uuid4(),
        tournament_id=uuid4(),
        order_no=1,
        type=StageType.single_elimination,
        name='KO',
        settings=settings,
        status=StageStatus.draft,
    )


def _participants(count: int) -> list[RankedParticipant]:
    return [
        RankedParticipant(
            participant_id=uuid4(),
            seed=seed,
            created_at=STARTED_AT + timedelta(minutes=seed),
        )
        for seed in range(1, count + 1)
    ]


def _play(specs, variant: int) -> list[RankedMatch]:
    """Play the bracket: the winner of a match changes with the match
    and the variant, a bye is won by its only participant."""
    outcomes: dict[int, dict[str, object]] = {}
    played = []
    for spec in sorted(specs, key=lambda spec: (spec.round_no, spec.match_no)):
        participant_ids = [
            _slot_participant(slot, outcomes) for slot in spec.slots
        ]
        present = [pid for pid in participant_ids if pid]
        winner_id = (
            present[(spec.match_no * 7 + variant) % 3 % 2]
            if len(present) == 2
            else None
        )
        if len(present) == 1:
            winner_id = present[0]
        loser_id = next((pid for pid in present if pid != winner_id), None)
        outcomes[spec.match_no] = {'winner': winner_id, 'loser': loser_id}
        played.append(
            RankedMatch(
                round_no=spec.round_no,
                participant_ids=present,
                winner_id=winner_id,
                is_for_third_place=all(
                    slot.source_outcome == 'loser' for slot in spec.slots
                ),
            )
        )
    return played


def _slot_participant(slot, outcomes):
    if slot.source_match_no is None:
        return slot.participant_id
    return outcomes[slot.source_match_no][slot.source_outcome]


def _semifinalists(matches: list[RankedMatch]) -> set:
    rounds = sorted({m.round_no for m in matches if not m.is_for_third_place})
    if len(rounds) < 2:
        return {pid for m in matches for pid in m.participant_ids}
    semi_round = rounds[-2]
    return {
        pid
        for m in matches
        if m.round_no == semi_round
        for pid in m.participant_ids
    }


@pytest.mark.parametrize('participant_count', range(2, 65))
def test_best_four_are_the_semifinalists(participant_count):
    participants = _participants(participant_count)
    specs = ENGINE.generate(
        _stage(**{PLAY_UNTIL_REMAINING_KEY: None}),
        [p.participant_id for p in participants],
    ).unwrap()
    matches = _play(specs, participant_count)

    ranking = rank_by_round_reached(matches, participants)

    assert len(ranking) == participant_count
    assert set(ranking[:4]) == _semifinalists(matches)
    final = next(
        m
        for m in matches
        if m.round_no == max(m.round_no for m in matches)
        and not m.is_for_third_place
    )
    assert ranking[0] == final.winner_id
    third_place = [m for m in matches if m.is_for_third_place]
    if third_place:
        assert ranking[2] == third_place[0].winner_id


@pytest.mark.parametrize('remaining', [2, 4, 8, 16, 32, 64])
@pytest.mark.parametrize('factor', [(1, 1), (2, -1), (2, 0), (2, 1)], ids=str)
def test_stopped_round_leaves_as_many_as_advance(remaining, factor):
    """N+1, 2N-1, 2N and 2N+1 participants for N who advance."""
    multiplier, offset = factor
    participant_count = remaining * multiplier + offset
    participants = _participants(participant_count)
    specs = ENGINE.generate(
        _stage(**{PLAY_UNTIL_REMAINING_KEY: remaining}),
        [p.participant_id for p in participants],
    ).unwrap()
    matches = _play(specs, participant_count)

    ranking = rank_by_round_reached(matches, participants)

    losers = {
        pid for m in matches for pid in m.participant_ids if pid != m.winner_id
    }
    survivors = [p for p in participants if p.participant_id not in losers]
    played = [m for m in matches if len(m.participant_ids) == 2]
    assert len(survivors) == remaining
    assert len(played) == participant_count - remaining
    assert len(played) == count_played_matches(
        participant_count, remaining, with_third_place=False
    )
    # Those left advance, ordered by their seed.
    assert ranking[:remaining] == [p.participant_id for p in survivors]
    assert not any(m.is_for_third_place for m in matches)


def _every_count_for_every_size():
    return [
        (remaining, participant_count)
        for remaining in [8, 16, 32, 64]
        for participant_count in range(
            remaining + 1, max(64, 2 * remaining + 1) + 1
        )
    ]


@pytest.mark.parametrize(
    ('remaining', 'participant_count'), _every_count_for_every_size()
)
def test_every_count_stops_with_as_many_as_advance(
    remaining, participant_count
):
    participants = _participants(participant_count)
    specs = ENGINE.generate(
        _stage(**{PLAY_UNTIL_REMAINING_KEY: remaining}),
        [p.participant_id for p in participants],
    ).unwrap()
    matches = _play(specs, participant_count)

    ranking = rank_by_round_reached(matches, participants)

    losers = {
        pid for m in matches for pid in m.participant_ids if pid != m.winner_id
    }
    assert participant_count - len(losers) == remaining
    assert set(ranking[:remaining]).isdisjoint(losers)
    assert sum(len(m.participant_ids) == 2 for m in matches) == (
        participant_count - remaining
    )


@pytest.mark.parametrize('participant_count', [2, 3, 4, 8])
def test_too_few_participants_need_no_stopped_round(participant_count):
    participant_ids = [uuid4() for _ in range(participant_count)]
    stage = _stage(**{PLAY_UNTIL_REMAINING_KEY: 8})

    assert ENGINE.validate(stage, participant_ids).is_err()
    assert ENGINE.generate(stage, participant_ids).is_err()


@pytest.mark.parametrize('participant_count', [2, 5, 13, 33])
def test_stage_without_the_setting_is_generated_as_before(participant_count):
    participant_ids = [uuid4() for _ in range(participant_count)]
    core_engine = get_single_elimination_engine()
    for settings in [{}, {'include_consolation_final': False}]:
        stage = _stage(**settings)
        assert ENGINE.generate(stage, participant_ids) == core_engine.generate(
            stage, participant_ids
        )
        assert ENGINE.validate(stage, participant_ids) == Ok(None)
    assert ENGINE.mode == core_engine.mode


def test_advance_is_delegated():
    stage = _stage()
    winner_id = uuid4()
    downstream = [(uuid4(), 1)]

    assert ENGINE.advance(stage, winner_id, downstream) == (
        get_single_elimination_engine().advance(stage, winner_id, downstream)
    )


@pytest.mark.parametrize(
    ('raw_value', 'expected'),
    [(None, Ok(None)), ('', Ok(None)), (8, Ok(8)), ('16', Ok(16))],
)
def test_valid_settings(raw_value, expected):
    assert (
        parse_play_until_remaining({PLAY_UNTIL_REMAINING_KEY: raw_value})
        == expected
    )
    assert parse_play_until_remaining(None) == Ok(None)


@pytest.mark.parametrize('raw_value', [0, 1, 3, 12, 'x', [8]])
def test_invalid_settings(raw_value):
    stage = _stage(**{PLAY_UNTIL_REMAINING_KEY: raw_value})

    assert parse_play_until_remaining(stage.settings).is_err()
    assert ENGINE.generate(stage, [uuid4() for _ in range(20)]).is_err()
    assert ENGINE.validate(stage, [uuid4() for _ in range(20)]).is_err()


def test_only_single_elimination_with_the_setting_is_a_knockout_round():
    key = {PLAY_UNTIL_REMAINING_KEY: None}

    assert is_knockout_preliminary(StageType.single_elimination, key)
    assert is_knockout_preliminary('single_elimination', key)
    assert not is_knockout_preliminary(StageType.single_elimination, {})
    assert not is_knockout_preliminary(StageType.single_elimination, None)
    assert not is_knockout_preliminary(StageType.double_elimination, key)


@pytest.mark.parametrize(
    ('participant_count', 'size'), [(2, 2), (3, 4), (8, 8), (9, 16), (64, 64)]
)
def test_bracket_size(participant_count, size):
    assert get_bracket_size(participant_count) == size


@pytest.mark.parametrize(
    ('bracket_size', 'remaining', 'round_no'),
    [(16, 8, 1), (16, 4, 2), (32, 8, 2), (16, 16, 0), (64, 2, 5)],
)
def test_last_round(bracket_size, remaining, round_no):
    assert get_last_round_no(bracket_size, remaining) == round_no


@pytest.mark.parametrize(
    ('participant_count', 'remaining', 'with_third_place', 'expected'),
    [
        (1, None, True, 0),
        (3, None, True, 2),
        (4, None, True, 4),
        (4, None, False, 3),
        (17, 8, False, 9),
        (8, 8, False, 0),
    ],
)
def test_played_matches(
    participant_count, remaining, with_third_place, expected
):
    assert (
        count_played_matches(
            participant_count, remaining, with_third_place=with_third_place
        )
        == expected
    )


def test_winner_of_a_bye_is_its_only_participant():
    participant_id = uuid4()

    assert get_winner_id({1: participant_id, 2: None}, None) == participant_id
    assert get_winner_id({1: participant_id, 2: uuid4()}, 1) == participant_id
    assert get_winner_id({1: None, 2: None}, None) is None


def test_ties_are_broken_by_seed_then_registration():
    first, second, third = _participants(3)
    unseeded = RankedParticipant(
        participant_id=uuid4(), seed=None, created_at=STARTED_AT
    )
    matches = [
        RankedMatch(
            round_no=1,
            participant_ids=[p.participant_id for p in (first, second)],
            winner_id=None,
        )
    ]

    assert rank_by_round_reached(matches, [unseeded, third, second, first]) == [
        third.participant_id,
        unseeded.participant_id,
        first.participant_id,
        second.participant_id,
    ]
