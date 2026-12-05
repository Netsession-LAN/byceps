"""
byceps.services.netsession_tourney.blueprints.admin.wizard_step_access
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Common entry checks of the tournament creation wizard steps.

:Copyright: 2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from byceps.services.party.models import Party, PartyID
from byceps.util.views import redirect_to

from .result_helpers import get_party_or_404
from .wizard_helpers import (
    assert_party_has_categories_or_redirect,
    get_create_wizard_state,
    is_wizard_details_complete,
    is_wizard_format_complete,
    is_wizard_schedule_complete,
)


WIZARD_STEPS = ('format', 'details', 'schedule', 'review')

# Completion check and endpoint of each step, in wizard order.
_STEP_CHECKS = (
    (is_wizard_format_complete, '.create_wizard_format'),
    (is_wizard_details_complete, '.create_wizard_details'),
    (is_wizard_schedule_complete, '.create_wizard_schedule'),
)


@dataclass(frozen=True, kw_only=True)
class WizardStepAccess:
    party: Party
    state: dict
    redirect: Any = None


def redirect_to_first_incomplete_step(
    party_id: PartyID, state: dict, step: str
) -> Any:
    """Return a redirect to the first incomplete step before `step`,
    or `None` if all of them are complete.
    """
    preceding_checks = _STEP_CHECKS[: WIZARD_STEPS.index(step)]
    for is_complete, endpoint in preceding_checks:
        if not is_complete(state):
            return redirect_to(endpoint, party_id=party_id)
    return None


def open_create_wizard_step(party_id, step: str) -> WizardStepAccess:
    """Load party and wizard state for `step`.

    `redirect` is set if the party has no categories yet or an earlier
    step is incomplete.
    """
    party = get_party_or_404(party_id)
    redirect_response = assert_party_has_categories_or_redirect(party)
    if redirect_response is not None:
        return WizardStepAccess(
            party=party, state={}, redirect=redirect_response
        )

    state = get_create_wizard_state(party.id)
    return WizardStepAccess(
        party=party,
        state=state,
        redirect=redirect_to_first_incomplete_step(party.id, state, step),
    )
