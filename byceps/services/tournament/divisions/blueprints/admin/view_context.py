"""
byceps.services.tournament.divisions.blueprints.admin.view_context
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What the detail page of a tournament shows of its divisions: the tab
(only once there is a division, or when asked for), and the hints in
the tabs of the stages and the participants.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from flask import request

from byceps.services.tournament.divisions.division_checkin import (
    count_division_checkins,
    get_division_checkin_phase,
)
from byceps.services.tournament.divisions.division_queries import (
    get_division_ids_by_participant,
    get_divisions,
    is_division_drawn,
)
from byceps.services.tournament.divisions.division_stages import (
    get_whole_field_stages,
)
from byceps.services.tournament.divisions.models import Division

from .forms import DivisionForm


TAB = 'divisions'
NO_DIVISION = 'none'


@dataclass(frozen=True, kw_only=True)
class DivisionRow:
    division: Division
    member_count: int
    checked_in_count: int
    is_drawn: bool
    stage_name: str | None
    checkin_phase: str

    @property
    def free_count(self) -> int | None:
        limit = self.division.participant_limit
        return max(limit - self.member_count, 0) if limit is not None else None


def collect_view_context(
    _party_id: Any, tournament: Any, context: dict[str, Any]
) -> dict[str, Any]:
    divisions = get_divisions(tournament.id)
    view_context: dict[str, Any] = {'tournament_divisions': divisions}
    if context.get('current_subtab') == TAB:
        view_context.update(
            _collect_tab_context(tournament, divisions, context)
        )
    return view_context


def _collect_tab_context(
    tournament: Any, divisions: list[Division], context: dict[str, Any]
) -> dict[str, Any]:
    stage_names = {stage.id: stage.name for stage in context['stages']}
    division_ids = get_division_ids_by_participant(tournament.id)
    selected = request.args.get('division', '').strip()
    return {
        'division_rows': [
            _build_row(division, stage_names) for division in divisions
        ],
        'division_form': DivisionForm(),
        'division_stage_choices': get_whole_field_stages(tournament.id),
        'division_ids_by_participant': division_ids,
        'division_filter': selected,
        'division_participants': _filter_participants(
            context['participants'], division_ids, selected
        ),
        'divisions_by_id': {division.id: division for division in divisions},
    }


def _build_row(division: Division, stage_names: dict) -> DivisionRow:
    checked_in, members = count_division_checkins(division.id)
    return DivisionRow(
        division=division,
        member_count=members,
        checked_in_count=checked_in,
        is_drawn=is_division_drawn(division),
        stage_name=stage_names.get(division.stage_id),
        checkin_phase=get_division_checkin_phase(division),
    )


def _filter_participants(
    participants: list[Any], division_ids: dict, selected: str
) -> list[Any]:
    if not selected:
        return participants
    if selected == NO_DIVISION:
        return [p for p in participants if p.id not in division_ids]
    return [p for p in participants if str(division_ids.get(p.id)) == selected]
