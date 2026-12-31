"""
byceps.services.tournament.best_of.blueprints.admin.registration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Add the fields for the number of games to the stage form of the
tournament admin blueprint.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import Blueprint

from byceps.services.tournament.blueprints import extension_points

from byceps.services.tournament.best_of.settings import GAME_COUNTS

from .form_fields import get_form_values
from .form_settings import parse_form_settings


_TEMPLATES = 'admin/tournament/best_of/'


def register_admin_parts(blueprint: Blueprint) -> None:
    blueprint.register_blueprint(
        Blueprint('best_of', __name__, template_folder='templates')
    )
    blueprint.add_app_template_global(get_form_values, 'best_of_form_values')
    blueprint.add_app_template_global(GAME_COUNTS, 'best_of_game_counts')

    extension_points.add_stage_form_settings_parser(parse_form_settings)
    extension_points.add_slot_template(
        'admin.tournament.stage_form.advanced',
        _TEMPLATES + '_stage_form_fields.html',
    )
