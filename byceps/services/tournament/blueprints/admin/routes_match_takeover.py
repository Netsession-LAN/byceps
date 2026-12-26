"""
byceps.services.tournament.blueprints.admin.routes_match_takeover
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Route to decide a match by taking over a participant's report.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import g
from flask_babel import gettext

from byceps.services.tournament.result_takeover import accept_reported_result
from byceps.util.framework.flash import flash_error, flash_success

from .authz import tournament_referee_required
from .result_helpers import _get_tournament_or_404, get_party_or_404
from .result_redirects import redirect_to_match_or_tournament_view


@tournament_referee_required
def match_report_accept(party_id, tournament_id, match_id, report_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    result = accept_reported_result(
        party.id, tournament.id, match_id, g.user.as_user(), report_id
    )
    if result.is_ok():
        flash_success(gettext('The report has been accepted.'))
    else:
        flash_error(result.unwrap_err())

    return redirect_to_match_or_tournament_view(
        party.id, tournament.id, match_id
    )


def register_match_takeover_routes(blueprint) -> None:
    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/matches/<uuid:match_id>/reports/<uuid:report_id>/accept',
        'match_report_accept',
        match_report_accept,
        methods=['POST'],
    )
