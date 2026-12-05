"""
byceps.services.tournament.blueprints.site.views
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Public pages of the tournament system. The routes live in the
`routes_*` modules; importing them registers them on the blueprint.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament.coin_naming import format_coin_amount
from byceps.services.tournament.coin_service import (
    get_coin_name_arguments_for_party,
)
from byceps.services.tournament.blueprints.extension_points import (
    get_slot_templates,
)
from byceps.services.tournament.display_filters import status_class
from byceps.services.tournament.extensions import register_site_extensions

from byceps.services.tournament.review_reasons import (
    get_review_reason_label,
)
from byceps.services.tournament.match_attention import is_confirmation_overdue
from byceps.services.tournament.match_tags import get_match_tags
from byceps.services.tournament.score_display import get_score_display
from . import (  # noqa: F401 (the imports register the routes)
    routes_bracket,
    routes_checkin,
    routes_index,
    routes_match,
    routes_match_answer,
    routes_pages,
    routes_preliminaries,
    routes_team_actions,
    routes_team_member_actions,
    routes_teams,
)
from .blueprint import blueprint
from .common import _get_tournament_or_404
from .match_label_kinds import display_match_label, get_match_kind_name
from .match_state_labels import register_filters


register_filters(blueprint)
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
blueprint.add_app_template_global(format_coin_amount, 'tournament_coin_amount')
blueprint.add_app_template_global(
    get_slot_templates, 'tournament_slot_templates'
)
blueprint.add_app_template_global(get_match_tags, 'tournament_match_tags')
blueprint.add_app_template_filter(status_class, 'tournament_status_class')
blueprint.add_app_template_filter(display_match_label, 'tournament_match_label')
blueprint.add_app_template_filter(get_match_kind_name, 'tournament_match_kind')
routes_checkin.register(blueprint, _get_tournament_or_404)
register_site_extensions(blueprint)

__all__ = ['blueprint']
