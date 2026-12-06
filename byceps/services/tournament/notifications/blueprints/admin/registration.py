"""
byceps.services.tournament.notifications.blueprints.admin.registration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Add the notification pages to the tournament admin blueprint.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import Blueprint
from flask_babel import gettext

from byceps.services.tournament.blueprints import extension_points

from .routes_forum_images import (
    register_discord_forum_image_edit_routes,
    register_discord_forum_image_upload_routes,
)
from .routes_party import register_party_routes
from .routes_tournament import register_tournament_routes
from .view_context import collect_view_context
from .wizard_discord import WIZARD_DETAILS_EXTENSION


def register_admin_parts(blueprint: Blueprint) -> None:
    """Add routes, templates and page additions to the admin blueprint."""
    blueprint.register_blueprint(
        Blueprint(
            'notifications',
            __name__,
            template_folder='templates',
        )
    )

    register_party_routes(blueprint)
    register_tournament_routes(blueprint)
    register_discord_forum_image_upload_routes(blueprint)
    register_discord_forum_image_edit_routes(blueprint)

    extension_points.add_admin_nav_item(
        extension_points.AdminNavItem(
            endpoint='tournament_admin.notifications_index',
            label=lambda: gettext('Notifications'),
            id='notifications',
            required_permission='tournament.view',
        )
    )
    extension_points.add_tournament_view_tab('notifications')
    extension_points.add_tournament_view_tab('discord')
    extension_points.add_tournament_view_context_provider(collect_view_context)
    extension_points.add_wizard_details_extension(WIZARD_DETAILS_EXTENSION)
