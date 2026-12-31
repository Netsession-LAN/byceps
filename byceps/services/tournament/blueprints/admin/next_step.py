"""
byceps.services.tournament.blueprints.admin.next_step
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The one next step on the overview of a tournament, depending on where
it stands (see `lifecycle_steps`): what is to be done, and the action
for it – or why it is not possible now.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from flask_babel import gettext, ngettext

from .lifecycle_steps import LifecycleStep
from .next_step_actions import manage_action, NextStep, tab_link
from .next_step_start import (
    build_checkin_step,
    build_draft_step,
    build_registration_step,
)
from .worklist_stages import get_undrawn_stages


def build_next_step(context: dict[str, Any]) -> NextStep:
    """Return the next step for the tournament of the page."""
    builder = _BUILDERS[context['lifecycle_step']]
    return builder(context['tournament'], context)


# match play


def _build_running_step(tournament: Any, context: dict[str, Any]) -> NextStep:
    attention_count = len(context['attention_matches'])
    if attention_count:
        return NextStep(
            text=ngettext(
                '%(num)s match needs a decision.',
                '%(num)s matches need a decision.',
                attention_count,
            ),
            **tab_link(tournament, gettext('To the matches'), 'matches'),
        )

    undrawn_stages = get_undrawn_stages(context)
    drawable_stage = next(
        (stage for stage, reason in undrawn_stages if reason is None), None
    )
    if drawable_stage is not None:
        return NextStep(
            text=gettext(
                'Stage "%(name)s" is not drawn yet.', name=drawable_stage.name
            ),
            **manage_action(
                tournament,
                gettext('Draw'),
                '.view',
                args={'tab': 'seeding', 'stage_id': drawable_stage.id},
            ),
        )

    return _build_match_progress_step(tournament, context, undrawn_stages)


def _build_match_progress_step(
    tournament: Any,
    context: dict[str, Any],
    undrawn_stages: list[tuple[Any, str | None]],
) -> NextStep:
    open_count = context['open_match_count']
    if open_count:
        return NextStep(
            text=ngettext(
                '%(num)s match is still open.',
                '%(num)s matches are still open.',
                open_count,
            ),
            **tab_link(tournament, gettext('To the matches'), 'matches'),
        )

    if context['matches']:
        return _build_complete_step(tournament)

    reasons = [reason for _, reason in undrawn_stages if reason]
    return NextStep(
        text=gettext('No stage can be drawn now.'),
        refusal=' '.join(reasons) or None,
    )


def _build_complete_step(tournament: Any) -> NextStep:
    return NextStep(
        text=gettext('All matches have been played.'),
        **manage_action(
            tournament,
            gettext('Complete tournament'),
            '.close',
            action_method='post',
            confirmation=gettext(
                'Complete the tournament? Afterwards, players can no longer '
                'report results. Admins can still correct results.'
            ),
        ),
    )


# over


def _build_completed_step(tournament: Any, context: dict[str, Any]) -> NextStep:
    return NextStep(
        text=gettext(
            'The tournament is completed. The tournament page shows the '
            'final standings; you enter prizes in the "Prizes" tab.'
        ),
    )


def _build_canceled_step(tournament: Any, context: dict[str, Any]) -> NextStep:
    return NextStep(text=gettext('The tournament has been canceled.'))


_BUILDERS: dict[LifecycleStep, Callable[[Any, dict[str, Any]], NextStep]] = {
    LifecycleStep.draft: build_draft_step,
    LifecycleStep.registration: build_registration_step,
    LifecycleStep.check_in: build_checkin_step,
    LifecycleStep.running: _build_running_step,
    LifecycleStep.completed: _build_completed_step,
    LifecycleStep.canceled: _build_canceled_step,
}
