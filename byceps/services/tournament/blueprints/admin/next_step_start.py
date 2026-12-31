"""
byceps.services.tournament.blueprints.admin.next_step_start
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The next step of a tournament that has not started yet: publish it,
and start it once it can be started (or say why it cannot).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from flask_babel import gettext

from byceps.services.tournament.checkin_service import count_checkins
from byceps.services.tournament.checkin_windows import get_checkin_window
from byceps.services.tournament.display_filters import format_ns_datetime
from byceps.services.tournament.domain_service import validate_publishable
from byceps.services.tournament.models import (
    ParticipantStatus,
    TournamentStatus,
)
from byceps.services.tournament.registration_validation import (
    validate_bracket_ready_team_sizes,
)

from .next_step_actions import manage_action, NextStep, tab_link


def build_draft_step(tournament: Any, context: dict[str, Any]) -> NextStep:
    if tournament.visible_on_site:
        text = gettext('The tournament is visible, but registration is closed.')
    else:
        text = gettext(
            'The tournament is not published yet. Nobody can register.'
        )

    return NextStep(
        text=text,
        **manage_action(
            tournament,
            gettext('Publish and open registration'),
            '.open_registration',
            action_method='post',
        ),
    )


def build_registration_step(
    tournament: Any, context: dict[str, Any]
) -> NextStep:
    if not context['stages']:
        return NextStep(
            text=gettext(
                'Registration is open. Create the stages before the '
                'tournament starts.'
            ),
            **tab_link(tournament, gettext('To the stages'), 'stages'),
        )

    return _build_start_step(
        tournament, context, _describe_registration(tournament)
    )


def _describe_registration(tournament: Any) -> str:
    deadline = tournament.registration_deadline
    if deadline is None:
        return gettext('Registration is open.')

    if deadline < datetime.utcnow():
        return gettext('The registration deadline has passed.')

    return gettext(
        'Registration is open until %(time)s.',
        time=format_ns_datetime(deadline),
    )


def build_checkin_step(tournament: Any, context: dict[str, Any]) -> NextStep:
    text = gettext(
        'Check-in is open until %(time)s.',
        time=format_ns_datetime(get_checkin_window(tournament).close_at),
    )
    if tournament.status == TournamentStatus.draft:
        return _build_start_step(tournament, context, text)

    counts = count_checkins(tournament) or (0, 0)
    checked_in = gettext(
        '%(checked_in)s of %(total)s participants checked in.',
        checked_in=counts[0],
        total=counts[1],
    )
    return NextStep(
        text=f'{text} {checked_in}',
        **manage_action(
            tournament,
            gettext('End check-in now'),
            '.checkin_end',
            action_method='post',
        ),
    )


def _build_start_step(
    tournament: Any, context: dict[str, Any], text: str
) -> NextStep:
    refusal = _get_start_refusal(tournament, context)
    if refusal is not None:
        return NextStep(text=text, refusal=refusal)

    return NextStep(
        text=text,
        **manage_action(
            tournament,
            gettext('Close registration and start tournament'),
            '.publish',
            action_method='post',
            confirmation=_get_start_notes(context),
        ),
    )


def _get_start_refusal(tournament: Any, context: dict[str, Any]) -> str | None:
    """Return why the tournament cannot be started now, as starting it
    would refuse it."""
    participants = context['participants']
    result = validate_bracket_ready_team_sizes(tournament, participants)
    if result.is_ok():
        result = validate_publishable(
            tournament, context['stages'], participants
        )

    return result.unwrap_err() if result.is_err() else None


def _get_start_notes(context: dict[str, Any]) -> str | None:
    """Return what the admin should know before starting, if anything."""
    notes = list(context['setup_warnings'])
    not_ready_names = [
        participant.name
        for participant in context['participants']
        if participant.status == ParticipantStatus.forming
    ]
    if not_ready_names:
        notes.append(
            gettext(
                'These teams are not ready and will be withdrawn (like a '
                'deregistration): %(names)s',
                names=', '.join(not_ready_names),
            )
        )

    return '\n\n'.join(notes) or None
