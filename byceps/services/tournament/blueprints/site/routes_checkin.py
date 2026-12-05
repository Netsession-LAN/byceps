"""
byceps.services.tournament.blueprints.site.routes_checkin
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Check-in of a player or team on the tournament page.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask import g
from flask_babel import gettext

from byceps.services.tournament.checkin_service import (
    check_in,
    get_checkin_phase,
)
from byceps.services.tournament.checkin_windows import get_checkin_window
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.result import Err, Ok
from byceps.util.views import login_required, redirect_to


def register(blueprint, get_tournament_or_404) -> None:
    blueprint.add_app_template_global(
        get_participant_checkin, 'tournament_participant_checkin'
    )

    @blueprint.post('/<slug>/checkin')
    @login_required
    def check_in_participant(slug):
        tournament = get_tournament_or_404(slug)
        match check_in(g.party.id, tournament.id, g.user.as_user()):
            case Ok(_):
                flash_success(gettext('You are checked in.'))
            case Err(message):
                flash_error(message)
        return redirect_to('.view_overview', slug=slug)


def get_participant_checkin(tournament, participant) -> dict:
    """The check-in window that applies to the participant, and its
    phase ('before', 'open', 'closed' or '' without a check-in)."""
    window = get_checkin_window(tournament, participant_id=participant.id)
    phase = get_checkin_phase(tournament, participant_id=participant.id)
    return {
        'phase': phase.value if phase is not None else '',
        'open_at': window.open_at,
        'close_at': window.close_at,
    }
