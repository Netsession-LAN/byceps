"""
byceps.services.tournament.divisions.blueprints.admin.routes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Create, change and delete divisions, and let a stage play one.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from flask import abort, g, request
from flask_babel import gettext

from byceps.services.tournament.blueprints.admin.result_helpers import (
    _get_tournament_or_404,
    get_party_or_404,
)
from byceps.services.tournament.divisions import (
    division_service,
    division_stages,
)
from byceps.services.tournament.divisions.division_queries import (
    find_division,
)
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.framework.templating import templated
from byceps.util.result import Err, Ok, Result
from byceps.util.views import permission_required, redirect_to

from .forms import build_update_form, DivisionForm
from .view_context import TAB


_PREFIX = '/for_party/<party_id>/tournaments/<uuid:tournament_id>/divisions'


def register_division_routes(blueprint) -> None:
    blueprint.add_url_rule(
        _PREFIX, 'division_create', division_create, methods=['POST']
    )
    blueprint.add_url_rule(
        _PREFIX + '/<uuid:division_id>/update',
        'division_update_form',
        division_update_form,
        methods=['GET'],
    )
    blueprint.add_url_rule(
        _PREFIX + '/<uuid:division_id>',
        'division_update',
        division_update,
        methods=['POST'],
    )
    blueprint.add_url_rule(
        _PREFIX + '/<uuid:division_id>/delete',
        'division_delete',
        division_delete,
        methods=['POST'],
    )
    blueprint.add_url_rule(
        _PREFIX + '/<uuid:division_id>/stage',
        'division_stage_set',
        division_stage_set,
        methods=['POST'],
    )


@permission_required('tournament.manage')
def division_create(party_id, tournament_id):
    party, tournament = _get_party_and_tournament(party_id, tournament_id)
    form = DivisionForm(request.form)
    if not form.validate():
        flash_error(_first_form_error(form))
        return redirect_to_tab(party.id, tournament.id)

    result = division_service.create_division(
        party.id, tournament.id, form.to_fields(), g.user.as_user()
    )
    flash_outcome(result, gettext('The division has been created.'))
    return redirect_to_tab(party.id, tournament.id)


@permission_required('tournament.manage')
@templated('admin/tournament/divisions/update_form')
def division_update_form(party_id, tournament_id, division_id, form=None):
    party, tournament = _get_party_and_tournament(party_id, tournament_id)
    division = _get_division_or_404(tournament.id, division_id)
    return {
        'party': party,
        'tournament': tournament,
        'division': division,
        'form': form if form is not None else build_update_form(division),
    }


@permission_required('tournament.manage')
def division_update(party_id, tournament_id, division_id):
    party, tournament = _get_party_and_tournament(party_id, tournament_id)
    division = _get_division_or_404(tournament.id, division_id)
    form = DivisionForm(request.form)
    if not form.validate():
        return division_update_form(party.id, tournament.id, division.id, form)

    result = division_service.update_division(
        party.id, tournament.id, division.id, form.to_fields(), g.user.as_user()
    )
    if result.is_err():
        flash_error(result.unwrap_err())
        return division_update_form(party.id, tournament.id, division.id, form)

    flash_success(gettext('The division has been saved.'))
    return redirect_to_tab(party.id, tournament.id)


@permission_required('tournament.manage')
def division_delete(party_id, tournament_id, division_id):
    party, tournament = _get_party_and_tournament(party_id, tournament_id)
    result = division_service.delete_division(
        party.id, tournament.id, division_id, g.user.as_user()
    )
    flash_outcome(result, gettext('The division has been deleted.'))
    return redirect_to_tab(party.id, tournament.id)


@permission_required('tournament.manage')
def division_stage_set(party_id, tournament_id, division_id):
    party, tournament = _get_party_and_tournament(party_id, tournament_id)
    result = division_stages.set_division_stage(
        party.id,
        tournament.id,
        division_id,
        parse_uuid(request.form.get('stage_id', '')),
        g.user.as_user(),
    )
    flash_outcome(result, gettext('The stage of the division has been set.'))
    return redirect_to_tab(party.id, tournament.id)


def _get_party_and_tournament(party_id, tournament_id) -> tuple[Any, Any]:
    party = get_party_or_404(party_id)
    return party, _get_tournament_or_404(party.id, tournament_id)


def _get_division_or_404(tournament_id, division_id):
    division = find_division(tournament_id, division_id)
    if division is None:
        abort(404)
    return division


def _first_form_error(form: DivisionForm) -> str:
    for field in form:
        if field.errors:
            return f'{field.label.text}: {field.errors[0]}'
    return gettext('Please check your input.')


def flash_outcome(result: Result[Any, str], success_message: str) -> None:
    match result:
        case Ok(_):
            flash_success(success_message)
        case Err(message):
            flash_error(message)


def redirect_to_tab(party_id, tournament_id, **args):
    return redirect_to(
        '.view', party_id=party_id, tournament_id=tournament_id, tab=TAB, **args
    )


def parse_uuid(value: str) -> UUID | None:
    try:
        return UUID(value.strip())
    except ValueError:
        return None
