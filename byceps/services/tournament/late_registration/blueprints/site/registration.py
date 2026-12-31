"""
byceps.services.tournament.late_registration.blueprints.site.registration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Tell the players on the overview page of a running tournament that it
still takes registrations.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from flask import Blueprint

from byceps.services.tournament.blueprints import extension_points
from byceps.services.tournament.late_registration import (
    late_registration_queries,
)


def register_site_parts(blueprint: Blueprint) -> None:
    """Add the template and its context to the site blueprint."""
    blueprint.register_blueprint(
        Blueprint('late_registration', __name__, template_folder='templates')
    )
    extension_points.add_site_tournament_context_provider(
        collect_tournament_context
    )
    extension_points.add_slot_template(
        'site.tournament.overview',
        'site/tournament/late_registration/_note.html',
    )


def collect_tournament_context(
    _party_id: Any, tournament: Any
) -> dict[str, Any]:
    if not late_registration_queries.is_open(tournament):
        return {}

    return {
        'site_late_registration_by_admins_only': (
            late_registration_queries.has_checkin_ended(
                tournament, datetime.utcnow()
            )
        ),
    }
