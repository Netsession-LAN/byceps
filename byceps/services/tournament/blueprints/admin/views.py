"""
byceps.services.tournament.blueprints.admin.views
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.metrics.metrics_service import register_metric_collector
from byceps.services.tournament.blueprints.assets import (
    create_assets_blueprint,
)
from byceps.services.tournament.blueprints.extension_points import (
    add_admin_nav_items,
    get_slot_templates,
)
from byceps.services.tournament.blueprints.site.match_label_kinds import (
    display_match_label,
    get_match_kind_name,
)
from byceps.services.tournament.blueprints.site.match_state_labels import (
    bracket_label,
)
from byceps.services.tournament.coin_service import (
    get_coin_name_arguments_for_party,
)
from byceps.services.tournament.display_filters import (
    format_ns_datetime,
    raw_enum_label,
    status_class,
)
from byceps.services.tournament.enum_labels import (
    enum_label,
    match_state_label,
    report_mode_label,
    stage_display_name,
)
from byceps.services.tournament.extensions import register_admin_extensions
from byceps.services.tournament.metrics_service import collect_metrics
from byceps.util.framework.blueprint import create_blueprint

from byceps.services.tournament.review_reasons import (
    get_review_reason_label,
)
from byceps.services.tournament.match_attention import is_confirmation_overdue
from byceps.services.tournament.match_tags import get_match_tags
from byceps.services.tournament.score_display import get_score_display
from . import (
    lifecycle_steps,
    routes_checkin,
    routes_create,
    routes_overview,
    routes_participants_matches,
    routes_stage_management,
    routes_structure,
    routes_tournament,
)
from .result_helpers import get_dropped_participants, get_round_neighbours


blueprint = create_blueprint('tournament_admin', __name__)
blueprint.register_blueprint(create_assets_blueprint())
blueprint.add_app_template_filter(enum_label, 'tournament_label')
blueprint.add_app_template_global(
    match_state_label, 'tournament_match_state_label'
)
blueprint.add_app_template_filter(bracket_label, 'tournament_match_state')
blueprint.record_once(
    lambda state: register_metric_collector(state.app, collect_metrics)
)
blueprint.add_app_template_filter(report_mode_label, 'tournament_report_mode')
blueprint.add_app_template_filter(stage_display_name, 'tournament_stage_type')
blueprint.add_app_template_global(
    get_dropped_participants, 'tournament_dropped_participants'
)
blueprint.add_app_template_filter(format_ns_datetime, 'tournament_datetime')
blueprint.add_app_template_filter(raw_enum_label, 'tournament_raw_label')
blueprint.add_app_template_filter(status_class, 'tournament_status_class')
blueprint.add_app_template_global(
    get_round_neighbours, 'tournament_round_neighbours'
)
blueprint.add_app_template_global(
    add_admin_nav_items, 'tournament_add_extension_nav_items'
)
blueprint.add_app_template_global(
    get_slot_templates, 'tournament_slot_templates'
)
blueprint.add_app_template_global(get_match_tags, 'tournament_match_tags')
blueprint.add_app_template_filter(display_match_label, 'tournament_match_label')
blueprint.add_app_template_filter(get_match_kind_name, 'tournament_match_kind')
blueprint.add_app_template_global(
    get_coin_name_arguments_for_party, 'tournament_coin_names'
)
blueprint.add_app_template_global(
    get_review_reason_label, 'tournament_review_reason'
)
blueprint.add_app_template_global(get_score_display, 'tournament_score_display')
blueprint.add_app_template_global(
    is_confirmation_overdue, 'tournament_confirmation_overdue'
)
blueprint.add_app_template_global(
    lifecycle_steps.build_bar_steps, 'tournament_lifecycle_bar'
)
blueprint.add_app_template_global(
    lifecycle_steps.get_tournament_lifecycle_step, 'tournament_lifecycle_step'
)
blueprint.add_app_template_filter(
    lifecycle_steps.get_lifecycle_label, 'tournament_lifecycle_label'
)
blueprint.add_app_template_filter(
    lifecycle_steps.get_lifecycle_state_class, 'tournament_lifecycle_class'
)

routes_overview.register(blueprint)
routes_create.register(blueprint)
routes_tournament.register(blueprint)
routes_stage_management.register(blueprint)
routes_structure.register(blueprint)
routes_participants_matches.register(blueprint)
routes_checkin.register(blueprint)

register_admin_extensions(blueprint)
