"""
byceps.services.tournament.divisions.blueprints.admin.registration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Add the division pages to the tournament admin blueprint.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import Blueprint

from byceps.services.tournament.blueprints import extension_points

from .routes import register_division_routes
from .routes_participants import register_participant_routes
from .view_context import collect_view_context, TAB


_TEMPLATES = 'admin/tournament/divisions/'


def register_admin_parts(blueprint: Blueprint) -> None:
    """Add routes, templates and page additions to the admin blueprint."""
    blueprint.register_blueprint(
        Blueprint('divisions', __name__, template_folder='templates')
    )

    register_division_routes(blueprint)
    register_participant_routes(blueprint)

    extension_points.add_tournament_view_tab(TAB)
    extension_points.add_tournament_view_context_provider(collect_view_context)
    for slot, template in [
        ('admin.tournament.tab_links', '_tab_link.html'),
        ('admin.tournament.tabs', '_tab.html'),
        ('admin.tournament.stages', '_stages_hint.html'),
        ('admin.tournament.participants', '_participants_hint.html'),
    ]:
        extension_points.add_slot_template(slot, _TEMPLATES + template)
