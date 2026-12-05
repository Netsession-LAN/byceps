"""
byceps.services.tournament.blueprints.admin.setup_checklist
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The checklist "Setup" on the overview of a tournament before it starts:
what is set up already, what is still open, and where to change it.

It only shows; it locks nothing (starting checks on its own).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from flask_babel import gettext, ngettext

from byceps.services.tournament.display_filters import format_ns_datetime
from byceps.services.tournament.enum_labels import enum_label

from byceps.services.tournament.models import TournamentStatus

from .lifecycle_steps import LifecycleStep


_SHOWN_STEPS = frozenset(
    {LifecycleStep.draft, LifecycleStep.registration, LifecycleStep.check_in}
)


@dataclass(frozen=True, kw_only=True)
class ChecklistRow:
    label: str
    summary: str
    done: bool
    tab: str
    anchor: str | None = None


@dataclass(frozen=True, kw_only=True)
class SetupChecklist:
    rows: list[ChecklistRow]
    times: str
    participants: str


def build_setup_checklist(context: dict[str, Any]) -> SetupChecklist | None:
    """Return the checklist, or `None` if the tournament has started or
    is over (a check-in after the start included)."""
    tournament = context['tournament']
    if (
        tournament.status != TournamentStatus.draft
        or context['lifecycle_step'] not in _SHOWN_STEPS
    ):
        return None

    return SetupChecklist(
        rows=[
            _basics_row(tournament),
            _structure_row(context['stages']),
            _rules_row(tournament, context.get('selected_rules_template')),
            _checkin_row(tournament),
            _prizes_row(context['prizes']),
        ],
        times=_times(tournament),
        participants=_participants(
            tournament, context['active_participant_count']
        ),
    )


def _basics_row(tournament: Any) -> ChecklistRow:
    places = (
        ngettext(
            '%(num)s place', '%(num)s places', tournament.participant_limit
        )
        if tournament.participant_limit
        else gettext('no limit')
    )
    summary = ', '.join(
        [
            str(enum_label(tournament.mode)),
            str(enum_label(tournament.registration_mode)),
            places,
        ]
    )
    return ChecklistRow(
        label=gettext('Basic data'),
        summary=summary,
        done=True,
        tab='settings',
        anchor='general',
    )


def _structure_row(stages: list[Any]) -> ChecklistRow:
    summary = (
        ngettext(
            '%(num)s stage: %(names)s',
            '%(num)s stages: %(names)s',
            len(stages),
            names=', '.join(stage.name for stage in stages),
        )
        if stages
        else gettext('no stage')
    )
    return ChecklistRow(
        label=gettext('Structure'),
        summary=summary,
        done=bool(stages),
        tab='stages',
    )


def _rules_row(tournament: Any, rules_template: Any) -> ChecklistRow:
    if rules_template is not None:
        summary = rules_template.title
    else:
        summary = tournament.rules_page_slug or gettext(
            'no rule template selected'
        )
    return ChecklistRow(
        label=gettext('Rules'),
        summary=summary,
        done=bool(tournament.rules_page_slug),
        tab='settings',
        anchor='general',
    )


def _checkin_row(tournament: Any) -> ChecklistRow:
    done = (
        tournament.checkin_open_at is not None
        and tournament.checkin_close_at is not None
    )
    summary = (
        f'{format_ns_datetime(tournament.checkin_open_at)}'
        f' – {format_ns_datetime(tournament.checkin_close_at)}'
        if done
        else gettext('off')
    )
    return ChecklistRow(
        label=gettext('Check-in'),
        summary=summary,
        done=done,
        tab='settings',
        anchor='checkin',
    )


def _prizes_row(prizes: list[Any]) -> ChecklistRow:
    summary = (
        ngettext('%(num)s prize', '%(num)s prizes', len(prizes))
        if prizes
        else gettext('none')
    )
    return ChecklistRow(
        label=gettext('Prizes'),
        summary=summary,
        done=bool(prizes),
        tab='prizes',
    )


def _times(tournament: Any) -> str:
    checkin = (
        format_ns_datetime(tournament.checkin_open_at)
        if tournament.checkin_open_at
        else gettext('off')
    )
    return gettext(
        'Start %(starts_at)s · registration deadline %(deadline)s'
        ' · check-in %(checkin)s',
        starts_at=format_ns_datetime(tournament.starts_at),
        deadline=format_ns_datetime(tournament.registration_deadline),
        checkin=checkin,
    )


def _participants(tournament: Any, count: int) -> str:
    if tournament.participant_limit:
        return gettext(
            '%(count)s of %(limit)s places taken',
            count=count,
            limit=tournament.participant_limit,
        )
    return ngettext(
        '%(num)s participant (no limit)',
        '%(num)s participants (no limit)',
        count,
    )
