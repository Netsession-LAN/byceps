"""
byceps.services.tournament.blueprints.admin.lifecycle_steps
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Where a tournament stands, as the admin pages show it: draft,
registration, check-in, match play, completed (or canceled).

This is derived for display only from the stored status, the
visibility, the registration flag and the check-in window; nothing of
it is stored.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from flask_babel import lazy_gettext

from byceps.services.tournament.checkin_service import (
    CheckinPhase,
    get_checkin_phase,
)
from byceps.services.tournament.models import Tournament, TournamentStatus


class LifecycleStep(Enum):
    draft = 'draft'
    registration = 'registration'
    check_in = 'check_in'
    running = 'running'
    completed = 'completed'
    canceled = 'canceled'


# The steps of the bar, in order. A canceled tournament has no bar.
BAR_STEPS = (
    LifecycleStep.draft,
    LifecycleStep.registration,
    LifecycleStep.check_in,
    LifecycleStep.running,
    LifecycleStep.completed,
)


_LABELS = {
    LifecycleStep.draft: lazy_gettext('Draft'),
    LifecycleStep.registration: lazy_gettext('Registration'),
    LifecycleStep.check_in: lazy_gettext('Check-in'),
    LifecycleStep.running: lazy_gettext('Match play'),
    LifecycleStep.completed: lazy_gettext('Completed'),
    LifecycleStep.canceled: lazy_gettext('Canceled'),
}


# colour classes of the `tag` badge (see `display_filters.status_class`)
_STATE_CLASSES = {
    LifecycleStep.draft: '',
    LifecycleStep.registration: 'color-info',
    LifecycleStep.check_in: 'color-info',
    LifecycleStep.running: 'color-success',
    LifecycleStep.completed: 'color-disabled',
    LifecycleStep.canceled: 'color-danger',
}


_FINAL_STEPS = {
    TournamentStatus.closed: LifecycleStep.completed,
    TournamentStatus.canceled: LifecycleStep.canceled,
}


@dataclass(frozen=True, kw_only=True)
class BarStep:
    """A step of the bar as the page shows it."""

    label: str
    is_current: bool
    is_dimmed: bool


def get_lifecycle_step(
    tournament: Tournament, checkin_phase: CheckinPhase | None
) -> LifecycleStep:
    """Return the step the tournament is at.

    A tournament that is not visible on the site stays a draft, even
    if its check-in window is open. A passed registration deadline does
    not end the registration step; that only ends with the start.
    """
    final_step = _FINAL_STEPS.get(tournament.status)
    if final_step is not None:
        return final_step

    if tournament.status == TournamentStatus.live:
        if checkin_phase == CheckinPhase.open:
            return LifecycleStep.check_in
        return LifecycleStep.running

    return _get_draft_step(tournament, checkin_phase)


def _get_draft_step(
    tournament: Tournament, checkin_phase: CheckinPhase | None
) -> LifecycleStep:
    if not tournament.visible_on_site:
        return LifecycleStep.draft

    if checkin_phase == CheckinPhase.open:
        return LifecycleStep.check_in

    if tournament.registration_open:
        return LifecycleStep.registration

    return LifecycleStep.draft


def get_tournament_lifecycle_step(tournament: Tournament) -> LifecycleStep:
    """Return the step the tournament is at now."""
    return get_lifecycle_step(tournament, get_checkin_phase(tournament))


def get_lifecycle_label(step: LifecycleStep) -> str:
    return str(_LABELS[step])


def get_lifecycle_state_class(step: LifecycleStep) -> str:
    return _STATE_CLASSES[step]


def build_bar_steps(tournament: Tournament) -> list[BarStep]:
    """Return the steps of the bar (none for a canceled tournament).

    The check-in step is dimmed if the tournament has no check-in.
    """
    checkin_phase = get_checkin_phase(tournament)
    current = get_lifecycle_step(tournament, checkin_phase)
    if current == LifecycleStep.canceled:
        return []

    return [
        BarStep(
            label=get_lifecycle_label(step),
            is_current=step == current,
            is_dimmed=step == LifecycleStep.check_in and checkin_phase is None,
        )
        for step in BAR_STEPS
    ]
