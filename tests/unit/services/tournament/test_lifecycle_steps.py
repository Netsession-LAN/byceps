"""
Where a tournament stands, as the admin pages show it: derived from the
stored status, the visibility, the registration flag and the check-in
window.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from types import SimpleNamespace

import pytest

from byceps.services.tournament.blueprints.admin.lifecycle_steps import (
    BAR_STEPS,
    get_lifecycle_step,
    LifecycleStep,
)
from byceps.services.tournament.checkin_service import CheckinPhase
from byceps.services.tournament.models import TournamentStatus


DRAFT = TournamentStatus.draft
LIVE = TournamentStatus.live
OPEN = CheckinPhase.open


def _tournament(status, *, visible=True, registration_open=True):
    return SimpleNamespace(
        status=status,
        visible_on_site=visible,
        registration_open=registration_open,
    )


@pytest.mark.parametrize(
    ('tournament', 'checkin_phase', 'expected'),
    [
        # completed and canceled, whatever else is set
        (_tournament(TournamentStatus.closed), OPEN, LifecycleStep.completed),
        (_tournament(TournamentStatus.canceled), OPEN, LifecycleStep.canceled),
        # not visible: a draft, even with an open check-in window
        (
            _tournament(DRAFT, visible=False),
            None,
            LifecycleStep.draft,
        ),
        (
            _tournament(DRAFT, visible=False),
            OPEN,
            LifecycleStep.draft,
        ),
        # an open check-in window, before and after the start
        (_tournament(DRAFT), OPEN, LifecycleStep.check_in),
        (
            _tournament(DRAFT, registration_open=False),
            OPEN,
            LifecycleStep.check_in,
        ),
        (_tournament(LIVE), OPEN, LifecycleStep.check_in),
        # started
        (_tournament(LIVE), None, LifecycleStep.running),
        (_tournament(LIVE), CheckinPhase.closed, LifecycleStep.running),
        (
            _tournament(LIVE, visible=False, registration_open=False),
            CheckinPhase.before,
            LifecycleStep.running,
        ),
        # visible with open registration
        (_tournament(DRAFT), None, LifecycleStep.registration),
        (_tournament(DRAFT), CheckinPhase.before, LifecycleStep.registration),
        (_tournament(DRAFT), CheckinPhase.closed, LifecycleStep.registration),
        # visible, but registration closed
        (
            _tournament(DRAFT, registration_open=False),
            None,
            LifecycleStep.draft,
        ),
    ],
)
def test_get_lifecycle_step(tournament, checkin_phase, expected):
    assert get_lifecycle_step(tournament, checkin_phase) == expected


def test_the_bar_has_every_step_but_canceled_in_order():
    assert BAR_STEPS == (
        LifecycleStep.draft,
        LifecycleStep.registration,
        LifecycleStep.check_in,
        LifecycleStep.running,
        LifecycleStep.completed,
    )
