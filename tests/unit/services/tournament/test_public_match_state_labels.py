"""
The site shows a match in review and a disputed match alike, as being
clarified.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.blueprints.site.match_state_labels import (
    bracket_label,
    open_label,
    public_state_label,
)
from byceps.services.tournament.models import MatchState


@pytest.mark.parametrize(
    'state', [MatchState.needs_admin_review, MatchState.disputed]
)
@pytest.mark.parametrize(
    'label', [bracket_label, open_label, public_state_label]
)
def test_a_match_the_admins_decide_is_being_clarified(label, state):
    assert label(state) == 'Being clarified'


def test_other_states_keep_their_label_in_lists():
    assert public_state_label(MatchState.completed) == 'Completed'
