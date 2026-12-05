"""
The stored registration modes.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.models import RegistrationMode


@pytest.mark.parametrize(
    ('stored_value', 'expected'),
    [
        ('solo', RegistrationMode.solo),
        ('team', RegistrationMode.team),
    ],
)
def test_stored_values_are_read(stored_value, expected):
    assert RegistrationMode(stored_value) == expected


@pytest.mark.parametrize('stored_value', ['teams', 'mixed'])
def test_unknown_value_is_refused(stored_value):
    with pytest.raises(ValueError):
        RegistrationMode(stored_value)
