"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.blueprints.admin.stage_builder_placement_points import (
    parse_ffa_placement_points_text,
)


@pytest.mark.parametrize(
    ('line', 'expected'),
    [
        ('1 = 10', (1, 1, 10)),
        ('Platz 1 = 10 Punkte', (1, 1, 10)),
        ('platz#2:6', (2, 2, 6)),
        ('PLATZ # 3 -> 4 Punkt', (3, 3, 4)),
        ('3-4 -> 2 pts', (3, 4, 2)),
        ('3 - 4 2pt', (3, 4, 2)),
        ('5 0', (5, 5, 0)),
    ],
)
def test_valid_lines(line, expected):
    rules = parse_ffa_placement_points_text(line).unwrap()

    from_place, to_place, points = expected
    assert rules == [
        {'from_place': from_place, 'to_place': to_place, 'points': points}
    ]


@pytest.mark.parametrize(
    'line',
    [
        'Platz',
        'platzplatz 1 = 10',
        '1 = 10 pts pts',
        'Punkte 1 = 10',
        '1 = = 10',
        '1 =',
        '1-2-3 = 4',
        'x 1 = 10',
    ],
)
def test_invalid_lines(line):
    result = parse_ffa_placement_points_text(line)

    assert result.unwrap_err() == (
        'Invalid placement-to-points scheme in line 1.'
    )
