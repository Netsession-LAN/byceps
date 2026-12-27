"""
byceps.services.tournament.waitlist.blueprints.admin.routes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Switch the waiting list on and off, and let those waiting move up.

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
from byceps.services.tournament.waitlist import waitlist_service
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.views import permission_required, redirect_to


_PREFIX = '/for_party/<party_id>/tournaments/<uuid:tournament_id>/waitlist'


def register_routes(blueprint) -> None:
    for rule, endpoint, view in [
        ('', 'waitlist_update', waitlist_update),
        ('/promote', 'waitlist_promote', waitlist_promote),
    ]:
        blueprint.add_url_rule(_PREFIX + rule, endpoint, view, methods=['POST'])


@permission_required('tournament.manage')
def waitlist_update(party_id, tournament_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    enabled = request.form.get('waitlist_enabled') == '1'
    notify_released = request.form.get('waitlist_notify_released') == '1'

    result = waitlist_service.set_enabled(
        party.id,
        tournament.id,
        enabled,
        g.user.as_user(),
        notify_released=notify_released,
    )
    if result.is_err():
        flash_error(result.unwrap_err())
    elif enabled:
        flash_success(gettext('The waiting list is switched on.'))
    else:
        flash_success(gettext('The waiting list is switched off.'))
    return _redirect_to_tab(party.id, tournament.id, 'settings')


@permission_required('tournament.manage')
def waitlist_promote(party_id, tournament_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    result = waitlist_service.promote_by_admin(
        party.id, tournament.id, g.user.as_user()
    )
    if result.is_err():
        flash_error(result.unwrap_err())
    else:
        count = len(result.unwrap().promoted)
        flash_success(
            ngettext(
                '%(num)s participant has moved up.',
                '%(num)s participants have moved up.',
                count,
            )
        )
    return _redirect_to_tab(party.id, tournament.id, 'participants')


def _redirect_to_tab(party_id, tournament_id, tab: str):
    return redirect_to(
        '.view', party_id=party_id, tournament_id=tournament_id, tab=tab
    )
