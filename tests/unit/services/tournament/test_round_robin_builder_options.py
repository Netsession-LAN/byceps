"""
:Copyright: 2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.stage_builder_settings import (
    validate_round_robin_builder_options,
)


INVALID_STRATEGY = 'Invalid round robin strategy.'
INVALID_GROUP_COUNT = (
    'The expert option requires a valid number of groups.'
)


@pytest.mark.parametrize(
    ('mode', 'group_count', 'expected'),
    [
        (None, None, None),
        ('standard', None, None),
        ('standard', 1, None),
        ('manual_group_count', 2, None),
        ('manual_group_count', 8, None),
        ('manual_group_count', None, INVALID_GROUP_COUNT),
        ('manual_group_count', 1, INVALID_GROUP_COUNT),
        ('manual_group_count', 0, INVALID_GROUP_COUNT),
        ('unknown', 4, INVALID_STRATEGY),
        ('', None, INVALID_STRATEGY),
    ],
)
def test_validate_round_robin_builder_options(mode, group_count, expected):
    assert validate_round_robin_builder_options(mode, group_count) == expected
