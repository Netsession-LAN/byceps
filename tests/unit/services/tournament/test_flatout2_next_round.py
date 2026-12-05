"""
Only FlatOut 2 rounds before the final have qualifiers for a next round.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.flatout2 import (
    flatout2_round_has_successor,
    get_flatout2_total_round_count,
)


@pytest.mark.parametrize(
    ('settings', 'round_no', 'expected'),
    [
        ({'flatout2_rounds': [{}, {}]}, 1, True),
        ({'flatout2_rounds': [{}, {}]}, 2, False),
        ({'round_count': 3}, 2, True),
        ({'round_count': 3}, 3, False),
        ({'round_count': '1'}, 1, False),
        # Without a configured number of rounds, the next round is open.
        ({}, 1, True),
        ({'round_count': 'many'}, 1, True),
        (
            {'builder_materialized_round_stage': True},
            1,
            True,
        ),
        (
            {
                'builder_materialized_round_stage': True,
                'builder_round_is_final': True,
            },
            1,
            False,
        ),
    ],
)
def test_flatout2_round_has_successor(settings, round_no, expected):
    assert flatout2_round_has_successor(settings, round_no) is expected


def test_configured_rounds_come_before_the_round_count():
    settings = {'flatout2_rounds': [{}, 'junk', {}], 'round_count': 5}

    assert get_flatout2_total_round_count(settings) == 2
