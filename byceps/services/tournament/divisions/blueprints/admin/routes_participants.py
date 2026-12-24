"""
byceps.services.tournament.divisions.blueprints.admin.routes_participants
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Put participants into divisions, and end the check-in of a division.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import g, request
from flask_babel import gettext, ngettext

from byceps.services.tournament.blueprints.admin.result_helpers import (
    _get_tournament_or_404,
    get_party_or_404,
)
from byceps.services.tournament.divisions.division_assignment import (
    assign_participant,
    Assignment,
)
from byceps.services.tournament.divisions.division_checkin import (
    end_division_checkin_now,
)
from byceps.services.tournament.divisions.division_distribution import (
    distribute_participants,
)
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.result import Err, Ok
from byceps.util.views import permission_required

from .routes import flash_outcome, parse_uuid, redirect_to_tab


_PREFIX = '/for_party/<party_id>/tournaments/<uuid:tournament_id>/divisions'


def register_participant_routes(blueprint) -> None:
    blueprint.add_url_rule(
        _PREFIX + '/participants/<uuid:participant_id>',
        'division_participant_assign',
        division_participant_assign,
        methods=['POST'],
    )
    blueprint.add_url_rule(
        _PREFIX + '/distribute',
        'divisions_distribute',
        divisions_distribute,
        methods=['POST'],
    )
    blueprint.add_url_rule(
        _PREFIX + '/<uuid:division_id>/checkin/end',
        'division_checkin_end',
        division_checkin_end,
        methods=['POST'],
    )


@permission_required('tournament.manage')
def division_participant_assign(party_id, tournament_id, participant_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    assignment = Assignment(
        participant_id=participant_id,
        division_id=parse_uuid(request.form.get('division_id', '')),
    )
    result = assign_participant(
        party.id, tournament.id, assignment, g.user.as_user()
    )
    flash_outcome(result, gettext('The division has been changed.'))
    return redirect_to_tab(
        party.id, tournament.id, division=request.form.get('filter') or None
    )


@permission_required('tournament.manage')
def divisions_distribute(party_id, tournament_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    match distribute_participants(party.id, tournament.id, g.user.as_user()):
        case Ok(count):
            flash_success(
                ngettext(
                    '%(num)s participant has been put into a division.',
                    '%(num)s participants have been put into a division.',
                    count,
                )
            )
        case Err(message):
            flash_error(message)
    return redirect_to_tab(party.id, tournament.id)


@permission_required('tournament.manage')
def division_checkin_end(party_id, tournament_id, division_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    result = end_division_checkin_now(
        party.id, tournament.id, division_id, g.user.as_user()
    )
    flash_outcome(result, gettext('The check-in has been ended.'))
    return redirect_to_tab(party.id, tournament.id)
