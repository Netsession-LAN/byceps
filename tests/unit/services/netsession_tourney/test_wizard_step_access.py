"""
:Copyright: 2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.netsession_tourney.blueprints.admin import (
    wizard_step_access,
)


FORMAT_DONE = {
    'category_id': 'c1',
    'mode': 'single',
    'registration_mode': 'solo',
    'team_size': 1,
    'substitute_count': 0,
    'participant_limit': 16,
    'coin_cost': 0,
    'coin_refund_policy': 'none',
    'coin_charge_mode': 'all_members',
}
DETAILS_DONE = {**FORMAT_DONE, 'slug': 'cs2', 'title': 'CS2'}
SCHEDULE_DONE = {**DETAILS_DONE, 'registration_open': True}


@pytest.fixture(autouse=True)
def fake_redirect(monkeypatch):
    monkeypatch.setattr(
        wizard_step_access,
        'redirect_to',
        lambda endpoint, party_id: (endpoint, party_id),
    )


@pytest.mark.parametrize(
    ('state', 'step', 'expected'),
    [
        ({}, 'format', None),
        ({}, 'details', '.create_wizard_format'),
        ({}, 'review', '.create_wizard_format'),
        (FORMAT_DONE, 'details', None),
        (FORMAT_DONE, 'schedule', '.create_wizard_details'),
        (FORMAT_DONE, 'review', '.create_wizard_details'),
        (DETAILS_DONE, 'schedule', None),
        (DETAILS_DONE, 'review', '.create_wizard_schedule'),
        (SCHEDULE_DONE, 'review', None),
    ],
)
def test_redirect_to_first_incomplete_step(state, step, expected):
    result = wizard_step_access.redirect_to_first_incomplete_step(
        'party-1', state, step
    )

    if expected is None:
        assert result is None
    else:
        assert result == (expected, 'party-1')
