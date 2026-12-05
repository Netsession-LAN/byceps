"""
byceps.services.tournament.blueprints.admin.worklist
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The work list on the overview of a tournament: the check-in, each stage
and the matches that need the admins – what is to be done on the day,
how far it is, and the action for it (or why it is not possible now).
Extensions add rows of their own (see `extension_points`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask import g
from flask_babel import gettext, ngettext

from byceps.services.tournament.blueprints.extension_points import (
    collect_worklist_rows,
    WorklistRow,
)
from byceps.services.tournament.checkin_service import (
    CheckinPhase,
    count_checkins,
    get_checkin_phase,
)
from byceps.services.tournament.display_filters import format_ns_datetime
from byceps.services.tournament.models import TournamentStatus

from .worklist_stages import build_stage_rows


_ACTIVE_STATUSES = frozenset({TournamentStatus.draft, TournamentStatus.live})


def build_worklist(party_id: Any, context: dict[str, Any]) -> list[WorklistRow]:
    """Return the rows of the work list (none once the tournament is
    over)."""
    tournament = context['tournament']
    if tournament.status not in _ACTIVE_STATUSES:
        return []

    rows = [
        *_build_checkin_rows(tournament),
        *build_stage_rows(tournament, context),
        *_build_attention_rows(tournament, context),
    ]
    rows.extend(collect_worklist_rows(party_id, tournament, context))
    return rows


# check-in


def _build_checkin_rows(tournament: Any) -> list[WorklistRow]:
    counts = count_checkins(tournament)
    phase = get_checkin_phase(tournament)
    if counts is None or phase is None:
        return []

    text = gettext(
        '%(checked_in)s of %(total)s participants checked in.',
        checked_in=counts[0],
        total=counts[1],
    )
    return [
        WorklistRow(
            title=gettext('Check-in'),
            text=f'{text} {_describe_checkin_window(tournament, phase)}',
            state=_get_checkin_state_label(phase),
            state_class=_CHECKIN_STATE_CLASSES[phase],
            **_get_end_checkin_action(tournament, phase),
        )
    ]


_CHECKIN_STATE_CLASSES = {
    CheckinPhase.before: 'color-disabled',
    CheckinPhase.open: 'color-info',
    CheckinPhase.closed: 'color-success',
}


def _get_checkin_state_label(phase: CheckinPhase) -> str:
    match phase:
        case CheckinPhase.before:
            return gettext('not open yet')
        case CheckinPhase.open:
            return gettext('open')
        case _:
            return gettext('ended')


def _describe_checkin_window(tournament: Any, phase: CheckinPhase) -> str:
    if phase == CheckinPhase.before:
        return gettext(
            'Opens at %(time)s.',
            time=format_ns_datetime(tournament.checkin_open_at),
        )
    if phase == CheckinPhase.open:
        return gettext(
            'Open until %(time)s.',
            time=format_ns_datetime(tournament.checkin_close_at),
        )
    return gettext(
        'Ended at %(time)s.',
        time=format_ns_datetime(tournament.checkin_close_at),
    )


def _get_end_checkin_action(tournament: Any, phase: CheckinPhase) -> dict:
    if phase != CheckinPhase.open or not g.user.has_permission(
        'tournament.manage'
    ):
        return {}

    return {
        'action_label': gettext('End check-in now'),
        'action_endpoint': '.checkin_end',
        'action_args': {
            'party_id': tournament.party_id,
            'tournament_id': tournament.id,
        },
        'action_method': 'post',
    }


# matches that need the admins


def _build_attention_rows(
    tournament: Any, context: dict[str, Any]
) -> list[WorklistRow]:
    if tournament.status != TournamentStatus.live:
        return []

    count = len(context['attention_matches'])
    return [
        WorklistRow(
            title=gettext('Needs you'),
            text=ngettext(
                '%(num)s match needs a decision.',
                '%(num)s matches need a decision.',
                count,
            )
            if count
            else gettext('No match needs you.'),
            state=gettext('open') if count else gettext('done'),
            state_class='color-warning' if count else 'color-success',
            action_label=gettext('To the matches') if count else None,
            action_endpoint='.view' if count else None,
            action_args={
                'party_id': tournament.party_id,
                'tournament_id': tournament.id,
                'tab': 'matches',
            },
        )
    ]
