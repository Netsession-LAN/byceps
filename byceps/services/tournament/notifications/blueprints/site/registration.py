"""
byceps.services.tournament.notifications.blueprints.site.registration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Add the notification subscriptions to the public tournament blueprint.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import Blueprint

from byceps.services.tournament.blueprints import extension_points

from .index_context import collect_index_context
from .routes import register_site_routes


def register_site_parts(blueprint: Blueprint) -> None:
    """Add routes, templates and page additions to the site blueprint."""
    blueprint.register_blueprint(
        Blueprint(
            'notifications',
            __name__,
            template_folder='templates',
        )
    )

    register_site_routes(blueprint)

    extension_points.add_site_index_context_provider(collect_index_context)
