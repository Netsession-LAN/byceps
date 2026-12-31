"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime

import pytest

from byceps.services.tournament.blueprints.admin.datetime_local import (
    deserialize_datetime_local,
)


@pytest.mark.parametrize(
    ('value', 'expected'),
    [
        ('2026-12-24T20:00', datetime(2026, 12, 24, 20, 0)),
        ('', None),
        (None, None),
        ('24.12.2026 20:00', None),
    ],
)
def test_deserialize_datetime_local(value, expected):
    assert deserialize_datetime_local(value) == expected
