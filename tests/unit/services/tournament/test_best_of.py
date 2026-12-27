"""
Best-of series: settings, roles of knockout matches, and the check of a
score.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.best_of.checks import check_series_score
from byceps.services.tournament.best_of.roles import assign_roles, MatchNode
from byceps.services.tournament.best_of.settings import (
    get_game_counts_by_round,
    has_series,
    resolve_game_count,
)


def _score(slot_1, slot_2):
    return {
        'display': f'{slot_1}:{slot_2}',
        'slots': {'1': slot_1, '2': slot_2},
    }


# score check


@pytest.mark.parametrize(
    ('game_count', 'winner_slot', 'score', 'accepted'),
    [
        (3, 1, _score(2, 0), True),
        (3, 2, _score(1, 2), True),
        (3, 1, _score(1, 0), False),  # too few
        (3, 1, _score(3, 0), False),  # too many
        (3, 1, _score(2, 2), False),  # tie
        (3, 1, _score(1, 1), False),  # tie
        (3, 2, _score(2, 0), False),  # the other side won
        (5, 1, _score(3, 2), True),
        (5, 1, _score(2, 1), False),
        (1, 2, _score(0, 1), True),
        (1, 2, _score(0, 2), False),
        (7, 1, _score('4', '3'), True),
        (9, 2, _score(4, 5), True),
        (9, 1, _score(5, 5), False),
    ],
)
def test_score_must_show_the_winner_of_the_series(
    game_count, winner_slot, score, accepted
):
    refusal = check_series_score(game_count, winner_slot, score)

    assert (refusal is None) == accepted


def test_refusal_names_the_wins_needed():
    refusal = check_series_score(5, 1, _score(2, 0))

    assert refusal == 'A best of 5 is won with 3 games, the loser has fewer.'


@pytest.mark.parametrize(
    ('winner_slot', 'score'),
    [
        (1, {'walkover': True}),
        (1, {}),
        (1, {'display': '1:0'}),
        (None, _score(1, 0)),
        (1, {'slots': {'1': 'won', '2': 0}}),
        (1, {'slots': {'1': 1, '2': 0, '3': 0}}),
    ],
)
def test_result_without_score_per_side_is_taken(winner_slot, score):
    assert check_series_score(3, winner_slot, score) is None


# settings


def test_without_settings_there_is_no_series():
    assert not has_series({})
    assert not has_series(None)
    assert resolve_game_count({}, 1, None) is None
    assert resolve_game_count({}, 3, 'final') is None


def test_invalid_numbers_are_ignored():
    settings = {
        'best_of': 4,
        'best_of_by_round': {'semi': True, 'final': '5', '2': 11},
    }

    assert not has_series(settings)
    assert get_game_counts_by_round(settings) == {}


SETTINGS = {
    'best_of': 1,
    'best_of_by_round': {'semi': 3, 'final': 5, '2': 7},
}


@pytest.mark.parametrize(
    ('settings', 'round_no', 'role', 'expected'),
    [
        (SETTINGS, 1, None, 1),
        (SETTINGS, 3, 'semi', 3),
        (SETTINGS, 4, 'final', 5),
        # A round number wins over the role.
        (SETTINGS, 2, 'semi', 7),
        # Without a number for the final, the final plays as the semi-final.
        ({'best_of_by_round': {'semi': 3}}, 4, 'final', 3),
        ({'best_of': 3, 'best_of_by_round': {'final': 5}}, 3, 'semi', 3),
        ({'best_of_by_round': {'final': 5}}, 1, None, None),
    ],
)
def test_round_number_before_role_before_stage(
    settings, round_no, role, expected
):
    assert resolve_game_count(settings, round_no, role) == expected


# roles


def _node(match_id, round_no, *sources):
    return MatchNode(id=match_id, round_no=round_no, sources=tuple(sources))


def test_roles_of_single_elimination_with_match_for_third_place():
    nodes = [
        _node('r1a', 1),
        _node('r1b', 1),
        _node('r1c', 1),
        _node('r1d', 1),
        _node('sf1', 2, ('r1a', 'winner'), ('r1b', 'winner')),
        _node('sf2', 2, ('r1c', 'winner'), ('r1d', 'winner')),
        _node('final', 3, ('sf1', 'winner'), ('sf2', 'winner')),
        _node('third', 3, ('sf1', 'loser'), ('sf2', 'loser')),
    ]

    assert assign_roles(nodes) == {
        'sf1': 'semi',
        'sf2': 'semi',
        'final': 'final',
        'third': 'semi',
    }


def test_roles_of_double_elimination():
    nodes = [
        _node('w1a', 1),
        _node('w1b', 1),
        _node('w2', 2, ('w1a', 'winner'), ('w1b', 'winner')),
        _node('l1', 2, ('w1a', 'loser'), ('w1b', 'loser')),
        _node('l2', 3, ('l1', 'winner'), ('w2', 'loser')),
        _node('gf1', 4, ('w2', 'winner'), ('l2', 'winner')),
        _node('gf2', 5, ('gf1', 'winner'), ('gf1', 'loser')),
    ]

    assert assign_roles(nodes) == {
        'w1a': 'semi',
        'w1b': 'semi',
        'w2': 'final',
        'l2': 'semi',
        'gf1': 'final',
        'gf2': 'final',
    }


def test_no_roles_without_matches():
    assert assign_roles([]) == {}
