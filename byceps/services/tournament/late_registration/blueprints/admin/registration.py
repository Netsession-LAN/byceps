"""
byceps.services.tournament.late_registration.blueprints.admin.registration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Add the switch of late registration to the tournament admin blueprint.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask import Blueprint, g, request
from flask_babel import gettext

from byceps.services.tournament.blueprints import extension_points
from byceps.services.tournament.blueprints.admin.result_helpers import (
    _get_tournament_or_404,
    get_party_or_404,
)
from byceps.services.tournament.late_registration import (
    late_registration_queries,
    late_registration_service,
)
from byceps.services.tournament.models import TournamentStatus
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.views import permission_required, redirect_to


_URL = (
    '/for_party/<party_id>/tournaments/<uuid:tournament_id>/late_registration'
)


def register_admin_parts(blueprint: Blueprint) -> None:
    """Add the route, the template and its context to the admin
    blueprint."""
    blueprint.register_blueprint(
        Blueprint('late_registration', __name__, template_folder='templates')
    )
    blueprint.add_url_rule(
        _URL,
        'late_registration_update',
        late_registration_update,
        methods=['POST'],
    )
    extension_points.add_tournament_view_context_provider(collect_view_context)
    extension_points.add_slot_template(
        'admin.tournament.settings.registration',
        'admin/tournament/late_registration/_settings_registration.html',
    )


def collect_view_context(
    party_id: Any, tournament: Any, context: dict[str, Any]
) -> dict[str, Any]:
    switchable = tournament.status in {
        TournamentStatus.draft,
        TournamentStatus.live,
    } and not late_registration_queries.is_field_drawn(tournament.id)
    return {
        'late_registration_enabled': late_registration_queries.is_enabled(
            tournament.id
        ),
        'late_registration_switchable': switchable,
    }


@permission_required('tournament.manage')
def late_registration_update(party_id, tournament_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    enabled = request.form.get('late_registration_enabled') == '1'

    result = late_registration_service.set_enabled(
        party.id, tournament.id, enabled, g.user.as_user()
    )
    if result.is_err():
        flash_error(result.unwrap_err())
    elif enabled:
        flash_success(gettext('Late registration is switched on.'))
    else:
        flash_success(gettext('Late registration is switched off.'))
    return redirect_to(
        '.view', party_id=party.id, tournament_id=tournament.id, tab='settings'
    )
