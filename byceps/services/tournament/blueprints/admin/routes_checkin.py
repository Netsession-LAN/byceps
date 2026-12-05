"""
byceps.services.tournament.blueprints.admin.routes_checkin
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Admins check participants in by hand (or take a check-in back), end the
check-in early, and see how many have checked in.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from uuid import UUID

from flask import g, request
from flask_babel import gettext

from byceps.services.tournament.checkin_ending import end_checkin_now
from byceps.services.tournament.checkin_service import (
    count_checkins,
    get_checkin_phase,
    set_checkin_by_admin,
)
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.result import Err, Ok
from byceps.util.views import permission_required, redirect_to

from .authz import tournament_referee_required
from .checkin_view import get_admin_checkin_label, get_admin_checkin_refusals
from .result_helpers import (
    _get_tournament_or_404,
    get_party_or_404,
    redirect_to_related_tournament_view,
)


# Where "End check-in now" returns to: the tab it was clicked on, or the
# page to draw a stage.
_END_CHECKIN_RETURN_TABS = frozenset({'overview', 'participants'})


def register(blueprint) -> None:
    _register_template_globals(blueprint)
    _register_checkin_end(blueprint)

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


def _register_template_globals(blueprint) -> None:
    blueprint.add_app_template_global(
        count_checkins, 'tournament_checkin_counts'
    )
    blueprint.add_app_template_global(
        get_checkin_phase, 'tournament_admin_checkin_phase'
    )
    blueprint.add_app_template_global(
        get_admin_checkin_refusals, 'tournament_admin_checkin_refusals'
    )
    blueprint.add_app_template_global(
        get_admin_checkin_label, 'tournament_checkin_label'
    )


def _register_checkin_end(blueprint) -> None:
    @blueprint.post(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/checkin/end'
    )
    @permission_required('tournament.manage')
    def checkin_end(party_id, tournament_id):
        party = get_party_or_404(party_id)
        tournament = _get_tournament_or_404(party.id, tournament_id)

        match end_checkin_now(party.id, tournament.id, g.user.as_user()):
            case Ok(_):
                flash_success(gettext('The check-in has been ended.'))
            case Err(message):
                flash_error(message)

        return _redirect_after_ending_checkin(party.id, tournament.id)


def _redirect_after_ending_checkin(party_id, tournament_id):
    stage_id = _parse_uuid(request.form.get('stage_id', ''))
    if stage_id is not None:
        return redirect_to(
            '.view',
            party_id=party_id,
            tournament_id=tournament_id,
            tab='seeding',
            stage_id=stage_id,
        )

    tab = request.form.get('return_to', '').strip()
    return redirect_to(
        '.view',
        party_id=party_id,
        tournament_id=tournament_id,
        tab=tab if tab in _END_CHECKIN_RETURN_TABS else 'overview',
    )


def _parse_uuid(value: str) -> UUID | None:
    try:
        return UUID(value.strip())
    except ValueError:
        return None
