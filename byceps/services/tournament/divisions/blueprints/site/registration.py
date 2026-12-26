"""
byceps.services.tournament.divisions.blueprints.site.registration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Show the divisions on the tournament page of the site.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import Blueprint

from byceps.services.tournament.blueprints import extension_points

from .context import collect_tournament_context


_TEMPLATES = 'site/tournament/divisions/'


def register_site_parts(blueprint: Blueprint) -> None:
    """Add templates and page additions to the site blueprint."""
    blueprint.register_blueprint(
        Blueprint('divisions', __name__, template_folder='templates')
    )

    extension_points.add_site_tournament_context_provider(
        collect_tournament_context
    )
    extension_points.add_slot_template(
        'site.tournament.participation', _TEMPLATES + '_own_division.html'
    )
    extension_points.add_slot_template(
        'site.tournament.overview', _TEMPLATES + '_divisions.html'
    )
