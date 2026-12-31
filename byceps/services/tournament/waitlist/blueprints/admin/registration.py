"""
byceps.services.tournament.waitlist.blueprints.admin.registration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Add the switch and the list of the waiting list to the tournament admin
blueprint.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import Blueprint

from byceps.services.tournament.blueprints import extension_points

from .routes import register_routes
from .view_context import collect_view_context


_TEMPLATES = 'admin/tournament/waitlist/'


def register_admin_parts(blueprint: Blueprint) -> None:
    """Add routes, templates and page additions to the admin blueprint."""
    blueprint.register_blueprint(
        Blueprint('waitlist', __name__, template_folder='templates')
    )

    register_routes(blueprint)

    extension_points.add_tournament_view_context_provider(collect_view_context)
    for slot, template in [
        ('admin.tournament.participants', '_participants.html'),
        (
            'admin.tournament.settings.registration',
            '_settings_registration.html',
        ),
    ]:
        extension_points.add_slot_template(slot, _TEMPLATES + template)
