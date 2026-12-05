"""
byceps.services.tournament.notifications.blueprints.admin.routes_match_reminders
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Remind the participants of a match that is ready to play, from the
Matches tab and from the page of the match.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import Blueprint, g
from flask_babel import gettext

from byceps.services.tournament.blueprints import extension_points
from byceps.services.tournament.blueprints.admin.authz import (
    tournament_referee_required,
)
from byceps.services.tournament.blueprints.admin.result_helpers import (
    _get_tournament_or_404,
    get_party_or_404,
)
from byceps.services.tournament.blueprints.admin.result_redirects import (
    redirect_to_match_or_tournament_view,
)
from byceps.services.tournament.notifications.match_reminders import (
    remind_match_participants,
)
from byceps.util.framework.flash import flash_error, flash_success


_TEMPLATES = 'admin/tournament/notifications/'


def register_match_reminder_parts(blueprint: Blueprint) -> None:
    """Add the route and the buttons to the admin blueprint."""
    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>'
        '/matches/<uuid:match_id>/remind',
        'match_remind',
        match_remind,
        methods=['POST'],
    )
    for slot, template in [
        ('admin.tournament.matches.actions', '_match_remind_button.html'),
        ('admin.tournament.match.actions', '_match_remind_section.html'),
    ]:
        extension_points.add_slot_template(slot, _TEMPLATES + template)


@tournament_referee_required
def match_remind(party_id, tournament_id, match_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    result = remind_match_participants(
        party.id, tournament.id, match_id, g.user.as_user()
    )
    if result.is_err():
        flash_error(result.unwrap_err())
    else:
        flash_success(gettext('The participants have been reminded.'))

    return redirect_to_match_or_tournament_view(
        party.id, tournament.id, match_id
    )
