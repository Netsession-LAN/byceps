"""
byceps.services.tournament.blueprints.admin.routes_checkin
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Admins check participants in by hand (or take a check-in back), and see
how many have checked in.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from uuid import UUID

from flask import g, request
from flask_babel import gettext

from byceps.services.tournament.checkin_service import (
    count_checkins,
    set_checkin_by_admin,
)
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.result import Err, Ok

from .authz import tournament_referee_required
from .result_helpers import (
    _get_tournament_or_404,
    get_party_or_404,
    redirect_to_related_tournament_view,
)


def register(blueprint) -> None:
    blueprint.add_app_template_global(
        count_checkins, 'tournament_checkin_counts'
    )

    @blueprint.post(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>'
        '/participants/<uuid:participant_id>/checkin'
    )
    @tournament_referee_required
    def participant_set_checkin(party_id, tournament_id, participant_id: UUID):
        party = get_party_or_404(party_id)
        tournament = _get_tournament_or_404(party.id, tournament_id)
        checked_in = request.form.get('checked_in') == '1'

        match set_checkin_by_admin(
            party.id,
            tournament.id,
            participant_id,
            checked_in,
            g.user.as_user(),
        ):
            case Ok(participant):
                flash_success(
                    gettext(
                        '%(name)s has been checked in.', name=participant.name
                    )
                    if checked_in
                    else gettext(
                        'Check-in of %(name)s has been revoked.',
                        name=participant.name,
                    )
                )
            case Err(message):
                flash_error(message)

        return redirect_to_related_tournament_view(party.id, tournament.id)
