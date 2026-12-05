"""
The state values: only the ones the tournament system sets.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.enum_labels import enum_label
from byceps.services.tournament.models import (
    MatchState,
    ParticipantStatus,
    RegistrationState,
)


@pytest.mark.parametrize(
    ('enum_class', 'expected_values'),
    [
        (ParticipantStatus, {'forming', 'ready', 'locked', 'dropped'}),
        (
            MatchState,
            {
                'pending',
                'ready',
                'pending_confirmation',
                'needs_admin_review',
                'completed',
                'disputed',
            },
        ),
        (RegistrationState, {'registered', 'canceled'}),
    ],
)
def test_state_values(enum_class, expected_values: set[str]):
    assert {member.value for member in enum_class} == expected_values


@pytest.mark.parametrize('enum_class', [ParticipantStatus, MatchState])
def test_every_state_value_has_a_label(enum_class):
    for member in enum_class:
        assert enum_label(member) != member.value
