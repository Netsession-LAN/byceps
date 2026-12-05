"""
byceps.services.tournament.blueprints.site.routes_match_page
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Data and template context parts of the public match page.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from flask import g
from flask_babel import gettext

from byceps.services.tournament.flatout2 import flatout2_round_has_successor
from byceps.services.tournament.models import MatchState
from byceps.services.tournament.report_refusal import admins_enter_results
from byceps.services.tournament.result_contest import (
    can_contest_completed_result,
)
from byceps.services.tournament.match_chat_authz import (
    may_user_read_match_chat,
)

from .match_helpers import (
    build_match_labels,
    build_skipped_double_grand_final_match_ids,
)
from .presentation_helpers import get_stage_duration_minutes
from .routes_match_view_data import (
    build_activity_items,
    compute_match_end_at,
    determine_match_user_permissions,
    find_bye_slot_ids,
    find_current_host_name,
    get_flatout2_round_details,
    get_sorted_match_slots,
    is_ffa_detail_match,
    load_match_activity,
    load_slot_participants,
    load_tournament_matches_with_slots_and_results,
    shows_preliminaries_tab,
)
from .slot_score_parsing import _parse_slot_scores
from .stage_filters import (
    _is_ffa_scoring_stage,
    _is_flatout2_stage,
    uses_only_ffa_simple_stages,
    uses_only_flatout2_stages,
)
from .stage_render_ffa_matches import build_ffa_match_detail_rows


@dataclass(frozen=True, kw_only=True)
class MatchPageData:
    tournament: Any
    match: Any
    stages: list[Any]
    stages_by_id: dict[Any, Any]
    matches: list[Any]
    slots_by_match_id: dict[Any, Any]
    results_by_match_id: dict[Any, Any]
    slots: list[Any]
    participants_by_id: dict[Any, Any]

    @property
    def stage(self):
        return self.stages_by_id.get(self.match.stage_id)

    @property
    def result(self):
        return self.results_by_match_id.get(self.match.id)


def load_match_page_data(
    tournament, match, stages, stages_by_id
) -> MatchPageData:
    matches, slots_by_match_id, results_by_match_id = (
        load_tournament_matches_with_slots_and_results(tournament)
    )
    slots = get_sorted_match_slots(match.id)
    return MatchPageData(
        tournament=tournament,
        match=match,
        stages=stages,
        stages_by_id=stages_by_id,
        matches=matches,
        slots_by_match_id=slots_by_match_id,
        results_by_match_id=results_by_match_id,
        slots=slots,
        participants_by_id=load_slot_participants(slots),
    )


def build_match_label(page: MatchPageData) -> str:
    match_labels_by_id = build_match_labels(
        page.matches, page.slots_by_match_id, page.stages_by_id
    )
    return match_labels_by_id.get(
        page.match.id, f'{gettext("Match")} #{page.match.match_no}'
    )


def build_match_end_at(page: MatchPageData):
    return compute_match_end_at(
        page.match, get_stage_duration_minutes(page.stage)
    )


def build_slot_context(page: MatchPageData) -> dict:
    bye_slot_ids = find_bye_slot_ids(page.match, page.slots)
    return {
        'slots': page.slots,
        'bye_slot_ids': bye_slot_ids,
        'has_bye_slot': bool(bye_slot_ids),
        'slot_scores': _parse_slot_scores(page.slots, page.result),
        'participants_by_id': page.participants_by_id,
        'result': page.result,
    }


def build_activity_context(page: MatchPageData) -> dict:
    (
        timeline_entries,
        chat_messages,
        chat_team_by_actor_user_id,
        users_by_id,
    ) = load_match_activity(
        page.tournament, page.match, page.participants_by_id
    )
    return {
        'timeline_entries': timeline_entries,
        'chat_messages': chat_messages,
        'activity_items': build_activity_items(timeline_entries, chat_messages),
        'users_by_id': users_by_id,
        'chat_team_by_actor_user_id': chat_team_by_actor_user_id,
    }


def build_ffa_context(page: MatchPageData, users_by_id) -> dict:
    stage = page.stage
    is_ffa_scoring_match = _is_ffa_scoring_stage(stage)
    is_flatout2_match = _is_flatout2_stage(stage)
    ffa_match_rows = []
    if is_ffa_detail_match(is_ffa_scoring_match, is_flatout2_match):
        ffa_match_rows = build_ffa_match_detail_rows(
            page.slots,
            page.participants_by_id,
            users_by_id,
            page.result,
            is_flatout2_match=is_flatout2_match,
        )
    current_host_participant_id, flatout2_round_races = (
        get_flatout2_round_details(page.match, stage, is_flatout2_match)
    )
    return {
        'is_ffa_scoring_match': is_ffa_scoring_match,
        'is_flatout2_match': is_flatout2_match,
        'current_host_participant_id': current_host_participant_id,
        'current_host_name': find_current_host_name(
            ffa_match_rows, current_host_participant_id
        ),
        'flatout2_round_races': flatout2_round_races,
        'flatout2_has_next_round': is_flatout2_match
        and flatout2_round_has_successor(
            stage.settings or {}, page.match.round_no
        ),
        'ffa_match_rows': ffa_match_rows,
    }


def build_permission_context(page: MatchPageData, ffa_context: dict) -> dict:
    """Return whether the current user may report a result, read the
    chat and write in it.

    Nobody reports a skipped grand final reset or an FFA match here.
    """
    can_report, can_chat = determine_match_user_permissions(
        page.tournament,
        page.match,
        page.slots,
        page.participants_by_id,
        page.stages_by_id,
    )
    skipped_match_ids = build_skipped_double_grand_final_match_ids(
        page.matches,
        page.slots_by_match_id,
        page.results_by_match_id,
        page.stages_by_id,
    )
    is_skipped_double_grand_final = page.match.id in skipped_match_ids
    is_ffa_detail = is_ffa_detail_match(
        ffa_context['is_ffa_scoring_match'], ffa_context['is_flatout2_match']
    )
    if is_skipped_double_grand_final or is_ffa_detail:
        can_report = False

    return {
        'can_report': can_report,
        'can_read_chat': may_user_read_match_chat(g.user),
        'can_chat': can_chat,
        'is_skipped_double_grand_final': is_skipped_double_grand_final,
        'can_answer_report': can_report and _waits_for_answer_by_user(page),
        'can_contest_result': _can_contest_result(page),
        'report_hint': _get_report_hint(page, can_report, can_chat),
    }


def _can_contest_result(page: MatchPageData) -> bool:
    if not g.user.authenticated or page.match.state != MatchState.completed:
        return False
    return can_contest_completed_result(page.match.id, g.user.id)


def _get_report_hint(page: MatchPageData, can_report, can_chat) -> str | None:
    """Tell a participant who cannot report here who does."""
    if can_report or not can_chat:
        return None
    if admins_enter_results(page.tournament, page.stage):
        return gettext('Results are entered by the tournament admins.')
    if page.match.state in _REPORTABLE_STATES and _is_team_match(page):
        return gettext('The team captain reports the result.')
    return None


_REPORTABLE_STATES = frozenset(
    {MatchState.ready, MatchState.pending_confirmation}
)


def _is_team_match(page: MatchPageData) -> bool:
    return any(
        participant.type.value == 'team'
        for participant in page.participants_by_id.values()
    )


def _waits_for_answer_by_user(page: MatchPageData) -> bool:
    """Tell whether a report of the other side waits for the current
    user's confirmation (the service checks the side again)."""
    if page.match.state != MatchState.pending_confirmation:
        return False
    result = page.results_by_match_id.get(page.match.id)
    return result is not None and result.submitted_by_user_id != g.user.id


def build_tab_context(page: MatchPageData) -> dict:
    is_flatout2_tournament = uses_only_flatout2_stages(
        page.stages, page.matches
    )
    return {
        'hide_bracket_tab': uses_only_ffa_simple_stages(
            page.stages, page.matches
        ),
        'show_preliminaries_tab': shows_preliminaries_tab(
            page.stages, is_flatout2_tournament
        ),
    }
