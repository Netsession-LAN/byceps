"""
byceps.services.tournament.blueprints.admin.routes_tournament_settings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Save one section of the settings tab of a tournament (see
`settings_sections`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask import abort, render_template, request
from flask_babel import gettext

from byceps.services.tournament.tournament_situation import TournamentAction
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.views import permission_required, redirect_to

from .result_helpers import _get_tournament_or_404, get_party_or_404
from .result_redirects import redirect_unless_allowed
from .routes_tournament_view import build_view_context
from .settings_sections import build_form, find_offered_section, save_section


def _show_again(party: Any, tournament_id: Any, section: Any, form: Any):
    """Show the settings tab with the form as it was sent."""
    context = build_view_context(
        party,
        tournament_id,
        'settings',
        settings_erroneous_forms={section.name: form},
    )
    return render_template('admin/tournament/view.html', **context)


def register_tournament_settings_routes(blueprint) -> None:
    @blueprint.post(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>'
        '/settings/<section_name>'
    )
    @permission_required('tournament.manage')
    def settings_update(party_id, tournament_id, section_name):
        party = get_party_or_404(party_id)
        tournament = _get_tournament_or_404(party.id, tournament_id)
        section = find_offered_section(section_name, party.id)
        if section is None:
            abort(404)

        redirect_response = redirect_unless_allowed(
            party.id,
            tournament,
            TournamentAction.change_settings,
            tab='settings',
        )
        if redirect_response is not None:
            return redirect_response

        form = build_form(section, party.id, tournament, formdata=request.form)
        if not form.validate():
            return _show_again(party, tournament.id, section, form)

        result = save_section(section, form, party.id, tournament)
        if result.is_err():
            flash_error(result.unwrap_err())
            return _show_again(party, tournament.id, section, form)

        flash_success(gettext('Settings have been saved.'))
        for message in result.unwrap().messages:
            flash_success(message)
        return redirect_to(
            '.view',
            party_id=party.id,
            tournament_id=tournament.id,
            tab='settings',
            _anchor=section.name,
        )
