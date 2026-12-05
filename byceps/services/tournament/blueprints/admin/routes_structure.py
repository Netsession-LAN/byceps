"""
byceps.services.tournament.blueprints.admin.routes_structure
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The actions of the tab "Structure": create the stages from a template,
replace the template, and change how many advance to the next stage.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import abort, g, request
from flask_babel import gettext

from byceps.services.tournament import stage_structure_service
from byceps.services.tournament.tournament_queries import (
    get_stages_for_tournament,
)
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.result import Err, Ok
from byceps.util.views import permission_required, redirect_to

from .result_helpers import _get_tournament_or_404, get_party_or_404
from .structure_templates import (
    build_template_form,
    find_offered_template,
    get_template_values,
)


def _redirect_to_structure(party_id, tournament_id, **args):
    return redirect_to(
        '.view',
        party_id=party_id,
        tournament_id=tournament_id,
        tab='stages',
        **args,
    )


def _flash_form_errors(form) -> None:
    for field in form:
        for error in field.errors:
            flash_error(f'{field.label.text}: {error}')


@permission_required('tournament.manage')
def structure_create(party_id, tournament_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    template = find_offered_template(tournament, request.form.get('template'))
    if template is None:
        abort(400)

    form = build_template_form(
        template, tournament.participant_limit, formdata=request.form
    )
    if not form.validate():
        _flash_form_errors(form)
        return _redirect_to_structure(
            party.id, tournament.id, template=template.key
        )

    match stage_structure_service.create_structure(
        tournament,
        template,
        get_template_values(template, form),
        g.user.as_user(),
    ):
        case Ok(_):
            flash_success(gettext('The structure has been created.'))
        case Err(message):
            flash_error(message)

    return _redirect_to_structure(
        party.id, tournament.id, template=template.key
    )


@permission_required('tournament.manage')
def structure_delete(party_id, tournament_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    match stage_structure_service.remove_structure(
        tournament, g.user.as_user()
    ):
        case Ok(_):
            flash_success(
                gettext('The stages have been deleted. Choose a template.')
            )
        case Err(message):
            flash_error(message)

    return _redirect_to_structure(party.id, tournament.id)


@permission_required('tournament.manage')
def stage_advance_update(party_id, tournament_id, stage_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    target = next(
        (
            stage
            for stage in get_stages_for_tournament(party.id, tournament.id)
            if stage.id == stage_id
        ),
        None,
    )
    if target is None:
        abort(404)

    count = request.form.get('qualifier_top_n', type=int)
    if count is None:
        flash_error(gettext('Please enter a number.'))
        return _redirect_to_structure(party.id, tournament.id)

    match stage_structure_service.set_qualifier_count(
        party.id, target, count, g.user.as_user()
    ):
        case Ok(_):
            flash_success(gettext('The number of qualifiers has been saved.'))
        case Err(message):
            flash_error(message)

    return _redirect_to_structure(party.id, tournament.id)


def register(blueprint) -> None:
    prefix = '/for_party/<party_id>/tournaments/<uuid:tournament_id>'
    blueprint.add_url_rule(
        f'{prefix}/structure',
        'structure_create',
        structure_create,
        methods=['POST'],
    )
    blueprint.add_url_rule(
        f'{prefix}/structure/delete',
        'structure_delete',
        structure_delete,
        methods=['POST'],
    )
    blueprint.add_url_rule(
        f'{prefix}/stages/<uuid:stage_id>/advance',
        'stage_advance_update',
        stage_advance_update,
        methods=['POST'],
    )
