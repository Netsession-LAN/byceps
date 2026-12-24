"""
byceps.services.tournament.qualifier_finals.blueprints.admin.registration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Add the fields of the stage form and the status of the automatic draw
in the tab of the stages to the tournament admin blueprint.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask import Blueprint

from byceps.services.tournament.blueprints import extension_points

from byceps.services.tournament.qualifier_finals.draw_status import (
    get_automatic_draw_statuses,
)
from .form_settings import get_form_values, parse_form_settings


_TEMPLATES = 'admin/tournament/qualifier_finals/'


def register_admin_parts(blueprint: Blueprint) -> None:
    blueprint.register_blueprint(
        Blueprint('qualifier_finals', __name__, template_folder='templates')
    )
    blueprint.add_app_template_global(
        get_form_values, 'qualifier_finals_form_values'
    )

    extension_points.add_stage_form_settings_parser(parse_form_settings)
    extension_points.add_tournament_view_context_provider(collect_view_context)
    extension_points.add_slot_template(
        'admin.tournament.stage_form.qualifiers',
        _TEMPLATES + '_stage_form_fields.html',
    )
    extension_points.add_slot_template(
        'admin.tournament.stages', _TEMPLATES + '_automatic_draws.html'
    )


def collect_view_context(
    party_id: Any, tournament: Any, context: dict[str, Any]
) -> dict[str, Any]:
    if context.get('current_subtab') != 'stages':
        return {}

    return {
        'qualifier_finals_draw_statuses': get_automatic_draw_statuses(
            party_id, context.get('stages', [])
        )
    }
