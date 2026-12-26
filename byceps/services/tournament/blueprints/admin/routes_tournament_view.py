"""
byceps.services.tournament.blueprints.admin.routes_tournament_view
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Route to show the tournament detail page (see `routes_tournament`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from byceps.services.tournament.blueprints.admin.result_helpers import (
    _get_tournament_or_404,
    get_party_or_404,
)
from byceps.services.tournament.blueprints.admin.routes_tournament_view_admins import (
    collect_admin_data,
)
from byceps.services.tournament.blueprints.admin.routes_tournament_view_data import (
    collect_category_context,
    collect_core_data,
    collect_match_groups,
    get_current_subtab,
)
from byceps.services.tournament.blueprints.admin.routes_tournament_view_forms import (
    collect_stage_builder_data,
    select_stage,
)
from byceps.services.tournament.blueprints.admin.routes_tournament_view_stage import (
    build_selected_stage_context,
)
from byceps.services.tournament.blueprints.admin.stage_builder_stage_display import (
    build_stage_display_rows,
    build_visible_stage_tabs,
)
from byceps.services.tournament.blueprints.admin.overview_results import (
    collect_overview_results,
)
from byceps.services.tournament.blueprints.admin.settings_sections import (
    build_settings_tab,
)
from byceps.services.tournament.blueprints.admin.setup_checklist import (
    build_setup_checklist,
)
from byceps.services.tournament.blueprints.admin.setup_warnings import (
    collect_setup_warnings,
)
from byceps.services.tournament.blueprints.admin.matches_worklist import (
    collect_matches_worklist,
)
from byceps.services.tournament.blueprints.admin.participants_view import (
    get_admin_addition_refusal,
)
from byceps.services.tournament.blueprints.admin.worklist import (
    build_worklist,
)
from byceps.services.tournament.blueprints.admin.lifecycle_steps import (
    get_tournament_lifecycle_step,
)
from byceps.services.tournament.blueprints.admin.next_step import (
    build_next_step,
)
from byceps.services.tournament.blueprints.extension_points import (
    collect_tournament_view_context,
)
from byceps.services.tournament.roster_lock import is_roster_locked
from byceps.services.tournament.stage_change_rules import (
    get_stage_change_refusal,
)
from byceps.services.tournament.screen_name_suggestions import (
    get_suggested_screen_names_for_party,
)
from byceps.services.tournament.tournament_closing import count_open_matches
from byceps.util.framework.templating import templated
from byceps.util.views import permission_required


# Template context keys in the order the detail page has always used.
VIEW_CONTEXT_KEYS = (
    'party',
    'tournament',
    'category',
    'selected_rules_template',
    'prizes',
    'current_subtab',
    'stages',
    'stage_tabs',
    'stage_display_rows',
    'participants',
    'participants_by_id',
    'roster_locked',
    'active_participant_count',
    'suggested_screen_names',
    'tournament_admin_users',
    'can_referee',
    'members_by_participant_id',
    'matches',
    'sorted_matches',
    'matches_by_stage',
    'stages_by_id',
    'match_labels_by_id',
    'slots_by_match_id',
    'results_by_match_id',
    'selected_stage',
    'selected_stage_matches',
    'selected_stage_slots_by_match_id',
    'selected_stage_match_labels_by_id',
    'selected_stage_results_by_match_id',
    'selected_stage_participants_by_id',
    'selected_stage_users_by_id',
    'selected_stage_slot_scores_by_match_id',
    'selected_stage_skipped_double_grand_final_match_ids',
    'selected_stage_bracket_sections',
    'selected_stage_round_based_sections',
    'selected_stage_swiss_bracket_sections',
    'selected_stage_state_counts',
    'stage_builder_meta_by_id',
    'stage_generation_state_by_id',
    'stage_builder_container_preview_meta_by_id',
    'setup_warnings',
    'attention_matches',
    'overdue_match_count',
    'counting_results_by_match_id',
    'changeable_stage_ids',
    'worklist_rows',
    'participant_addition_refusal',
    'match_situation_by_id',
    'match_situation_counts',
    'open_reports_by_match_id',
    'report_users_by_id',
    'open_match_count',
    'lifecycle_step',
    'next_step',
    'settings_tab',
    'setup_checklist',
)


def _collect_stage_context(
    party_id: Any, context: dict[str, Any]
) -> dict[str, Any]:
    stages = context['stages']
    stage_tabs = build_visible_stage_tabs(stages)
    stage_display_rows = build_stage_display_rows(stages)
    selected_stage = select_stage(stages, stage_tabs)
    return {
        'stage_tabs': stage_tabs,
        'stage_display_rows': stage_display_rows,
        'selected_stage': selected_stage,
        **build_selected_stage_context(party_id, selected_stage, context),
    }


def _get_changeable_stage_ids(tournament, stages) -> set:
    """Stages that may be changed now: in a draft all, while running
    those with nothing drawn yet."""
    return {
        stage.id
        for stage in stages
        if get_stage_change_refusal(
            tournament.status, tournament.id, stage.id, stage.settings or {}
        )
        is None
    }


def _finish_view_context(
    party_id: Any, tournament: Any, context: dict[str, Any]
) -> dict[str, Any]:
    context['suggested_screen_names'] = get_suggested_screen_names_for_party(
        party_id
    )
    context['roster_locked'] = is_roster_locked(tournament, datetime.utcnow())
    context['setup_warnings'] = collect_setup_warnings(
        tournament,
        context['stages'],
        context['participants'],
        context['matches'],
    )
    context.update(collect_overview_results(context))
    context.update(collect_matches_worklist(context))
    context['changeable_stage_ids'] = _get_changeable_stage_ids(
        tournament, context['stages']
    )
    context['worklist_rows'] = build_worklist(party_id, context)
    context['open_match_count'] = count_open_matches(tournament.id)
    context['lifecycle_step'] = get_tournament_lifecycle_step(tournament)
    context['next_step'] = build_next_step(context)
    context['setup_checklist'] = build_setup_checklist(context)
    context['participant_addition_refusal'] = get_admin_addition_refusal(
        tournament, context['active_participant_count']
    )
    context['settings_tab'] = (
        build_settings_tab(
            party_id, tournament, context.get('settings_erroneous_forms')
        )
        if context['current_subtab'] == 'settings'
        else None
    )
    view_context = {key: context[key] for key in VIEW_CONTEXT_KEYS}
    view_context.update(
        collect_tournament_view_context(party_id, tournament, context)
    )
    return view_context


def build_view_context(
    party: Any,
    tournament_id: Any,
    current_subtab: str,
    settings_erroneous_forms: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return the template context of the detail page."""
    tournament = _get_tournament_or_404(party.id, tournament_id)
    context: dict[str, Any] = {
        'party': party,
        'tournament': tournament,
        'current_subtab': current_subtab,
        'settings_erroneous_forms': settings_erroneous_forms,
    }
    context.update(collect_category_context(party.id, tournament))
    context.update(collect_core_data(party.id, tournament.id))
    context.update(collect_match_groups(context))
    context.update(collect_admin_data(party.id, tournament.id))
    context.update(_collect_stage_context(party.id, context))
    context.update(collect_stage_builder_data(party.id, tournament.id, context))
    return _finish_view_context(party.id, tournament, context)


def register_tournament_view_routes(blueprint) -> None:
    @blueprint.get('/for_party/<party_id>/tournaments/<uuid:tournament_id>')
    @permission_required('tournament.view')
    @templated
    def view(party_id, tournament_id):
        party = get_party_or_404(party_id)
        return build_view_context(party, tournament_id, get_current_subtab())
