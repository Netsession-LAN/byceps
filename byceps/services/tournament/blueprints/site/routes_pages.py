"""
byceps.services.tournament.blueprints.site.routes_pages
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Tournament pages: overview, participants, ranking, rules.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import (
    g,
    redirect,
    url_for,
)

from byceps.services.tournament.blueprints.extension_points import (
    collect_site_tournament_context,
)
from byceps.services.tournament.field_membership import (
    get_participant_ids_outside_field,
)
from byceps.services.tournament.models import TournamentStatus
from byceps.services.tournament.registration_validation import (
    get_team_members_for_participants,
)
from byceps.services.tournament.tournament_admin_service import (
    get_tournament_admin_user_ids,
)
from byceps.services.tournament.tournament_queries import (
    get_participants_for_tournament,
    get_stages_for_tournament,
)
from byceps.services.user import user_service
from byceps.util.framework.templating import templated

from .blueprint import blueprint
from .builder_helpers import get_builder_preliminary_stages
from .podium import build_podium_rows
from .common import (
    _find_tournament_rule_template,
    _get_tournament_or_404,
    build_overview_stage_type_label,
    build_public_tournament_status,
    get_main_nav_current_page_id,
    render_tournament_rule_template_body_html,
)
from .routes_pages_helpers import (
    build_current_user_overview_matches,
    build_current_user_team_role,
    build_preliminary_link_rows,
    build_prizes_with_html,
    build_ranking_subject_label,
    build_starts_at_label,
    build_starts_at_mobile_lines,
    collect_overview_user_ids,
    sort_admin_users,
)
from .stage_filters import (
    uses_only_ffa_simple_stages,
    uses_only_flatout2_stages,
)
from .tournament_ranking import compute_tournament_ranking
from .user_state_helpers import (
    get_captain_team_for_current_user,
    get_current_user_coin_balance,
    get_current_user_tournament_membership,
    get_party_coin_settings,
    get_registration_state_for_tournament,
)


@blueprint.get('/<slug>')
@templated
def view_overview(slug):
    tournament = _get_tournament_or_404(slug)
    stages = get_stages_for_tournament(g.party.id, tournament.id)
    registered, participants = _get_registered_and_field(tournament)
    members_by_participant_id = get_team_members_for_participants(
        {participant.id for participant in registered}
    )
    rule_template = _find_tournament_rule_template(tournament)
    preliminary_link_rows = build_preliminary_link_rows(tournament, stages)
    prizes = build_prizes_with_html(tournament.id)

    return {
        'tournament': tournament,
        'stage_type_label': build_overview_stage_type_label(stages),
        'starts_at_label': build_starts_at_label(tournament.starts_at),
        'starts_at_mobile_lines': build_starts_at_mobile_lines(
            tournament.starts_at
        ),
        **_build_overview_people(
            tournament, participants, members_by_participant_id
        ),
        'registration_state': get_registration_state_for_tournament(tournament),
        'public_status': build_public_tournament_status(tournament),
        'coin_settings': get_party_coin_settings(),
        'current_user_coin_balance': get_current_user_coin_balance(),
        'captain_team': get_captain_team_for_current_user(tournament.id),
        **_build_current_user_overview(
            tournament, stages, registered, members_by_participant_id
        ),
        'prizes': prizes,
        'podium_rows': build_podium_rows(g.party.id, tournament, prizes),
        'preliminary_link_rows': preliminary_link_rows,
        'rule_template': rule_template,
        'rules_html': render_tournament_rule_template_body_html(rule_template),
        'hide_bracket_tab': uses_only_ffa_simple_stages(stages, []),
        'show_preliminaries_tab': bool(get_builder_preliminary_stages(stages))
        and not uses_only_flatout2_stages(stages, []),
        'current_page': get_main_nav_current_page_id(),
        'current_tournament_page': 'overview',
        **collect_site_tournament_context(g.party.id, tournament),
    }


def _get_registered_and_field(tournament) -> tuple[list, list]:
    """Return all registered participants and those of the field.

    Who is registered, but outside the field (e.g. waiting), still sees
    their own participation.
    """
    registered = get_participants_for_tournament(
        g.party.id, tournament.id, include_outside_field=True
    )
    outside_field_ids = get_participant_ids_outside_field({tournament.id})
    field = [p for p in registered if p.id not in outside_field_ids]
    return registered, field


def _build_overview_people(
    tournament, participants, members_by_participant_id
) -> dict:
    admin_user_ids = get_tournament_admin_user_ids(tournament.id)
    users_by_id = user_service.get_users_indexed_by_id(
        collect_overview_user_ids(
            participants, members_by_participant_id, admin_user_ids
        ),
        include_avatars=True,
    )
    return {
        'admin_users': sort_admin_users(users_by_id, admin_user_ids),
        'participants': participants,
        'members_by_participant_id': members_by_participant_id,
        'users_by_id': users_by_id,
    }


def _build_current_user_overview(
    tournament, stages, participants, members_by_participant_id
) -> dict:
    membership = get_current_user_tournament_membership(
        participants,
        members_by_participant_id,
    )
    role_label, role_icon_id = build_current_user_team_role(membership)
    return {
        'current_user_tournament_membership': membership,
        'current_user_team_role_label': role_label,
        'current_user_team_role_icon_id': role_icon_id,
        'current_user_overview_matches': build_current_user_overview_matches(
            tournament,
            participants,
            {stage.id: stage for stage in stages},
            membership,
        ),
    }


@blueprint.get('/<slug>/participants')
@templated
def view_participants(slug):
    tournament = _get_tournament_or_404(slug)
    participants = get_participants_for_tournament(g.party.id, tournament.id)
    stages = get_stages_for_tournament(g.party.id, tournament.id)
    is_flatout2_tournament = uses_only_flatout2_stages(stages, [])
    members_by_participant_id = get_team_members_for_participants(
        {participant.id for participant in participants}
    )
    registration_state = get_registration_state_for_tournament(tournament)
    member_user_ids = {
        member.user_id
        for members in members_by_participant_id.values()
        for member in members
    }
    users_by_id = user_service.get_users_indexed_by_id(member_user_ids)
    captain_team = get_captain_team_for_current_user(tournament.id)
    current_page_id = get_main_nav_current_page_id()

    return {
        'tournament': tournament,
        'participants': participants,
        'members_by_participant_id': members_by_participant_id,
        'users_by_id': users_by_id,
        'captain_team': captain_team,
        'registration_state': registration_state,
        'hide_bracket_tab': uses_only_ffa_simple_stages(stages, []),
        'show_preliminaries_tab': bool(get_builder_preliminary_stages(stages))
        and not is_flatout2_tournament,
        'current_page': current_page_id,
        'current_tournament_page': 'participants',
    }


@blueprint.get('/<slug>/ranking')
@templated
def view_ranking(slug):
    tournament = _get_tournament_or_404(slug)
    ranking = compute_tournament_ranking(
        g.party.id,
        tournament.id,
        is_tournament_over=tournament.status == TournamentStatus.closed,
    )
    participants = ranking.participants
    stages = ranking.stages
    matches = ranking.matches
    user_ids = {
        participant.user_id
        for participant in participants
        if participant.user_id is not None
    }
    users_by_id = user_service.get_users_indexed_by_id(user_ids)
    ranking_subject_label = build_ranking_subject_label(participants)

    current_page_id = get_main_nav_current_page_id()

    return {
        'tournament': tournament,
        'ranking_rows': ranking.rows,
        'has_ranking_data': ranking.has_data,
        'is_final_ranking': ranking.is_final,
        'is_tournament_over': tournament.status == TournamentStatus.closed,
        'not_entered_participants': ranking.not_entered,
        'users_by_id': users_by_id,
        'ranking_subject_label': ranking_subject_label,
        'is_ffa_scoring_tournament': ranking.is_ffa_scoring,
        'is_flatout2_tournament': ranking.is_flatout2,
        'is_swiss_tournament': ranking.is_swiss,
        'hide_bracket_tab': uses_only_ffa_simple_stages(stages, matches),
        'show_preliminaries_tab': bool(get_builder_preliminary_stages(stages))
        and not ranking.is_flatout2,
        'current_page': current_page_id,
        'current_tournament_page': 'ranking',
    }


@blueprint.get('/<slug>/rules')
@templated
def view_rules(slug):
    tournament = _get_tournament_or_404(slug)
    stages = get_stages_for_tournament(g.party.id, tournament.id)
    is_flatout2_tournament = uses_only_flatout2_stages(stages, [])
    rule_template = _find_tournament_rule_template(tournament)
    if rule_template is None:
        return redirect(url_for('tournament.view_overview', slug=slug))
    rules_html = render_tournament_rule_template_body_html(rule_template)
    current_page_id = get_main_nav_current_page_id()
    return {
        'tournament': tournament,
        'rule_template': rule_template,
        'rules_html': rules_html,
        'hide_bracket_tab': uses_only_ffa_simple_stages(stages, []),
        'show_preliminaries_tab': bool(get_builder_preliminary_stages(stages))
        and not is_flatout2_tournament,
        'current_page': current_page_id,
        'current_tournament_page': 'rules',
    }
