"""
byceps.services.tournament.ticket_entries.blueprints.admin.registration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Add the page of the participants from tickets to the tournament admin
blueprint.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import Blueprint

from byceps.services.tournament.blueprints import extension_points

from .routes import register_routes
from .view_context import build_worklist_rows, collect_view_context, TAB


_TEMPLATES = 'admin/tournament/ticket_entries/'


def register_admin_parts(blueprint: Blueprint) -> None:
    """Add routes, templates and page additions to the admin blueprint."""
    blueprint.register_blueprint(
        Blueprint('ticket_entries', __name__, template_folder='templates')
    )

    register_routes(blueprint)

    extension_points.add_tournament_view_tab(TAB)
    extension_points.add_tournament_view_context_provider(collect_view_context)
    extension_points.add_worklist_row_provider(build_worklist_rows)
    for slot, template in [
        ('admin.tournament.tab_links', '_tab_link.html'),
        ('admin.tournament.tabs', '_tab.html'),
        ('admin.tournament.participants', '_participants_hint.html'),
        (
            'admin.tournament.settings.registration',
            '_settings_registration.html',
        ),
    ]:
        extension_points.add_slot_template(slot, _TEMPLATES + template)
