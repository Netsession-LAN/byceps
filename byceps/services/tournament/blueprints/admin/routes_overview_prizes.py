"""
byceps.services.tournament.blueprints.admin.routes_overview_prizes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Routes of the tournament prizes (see `routes_overview`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import abort, request
from flask_babel import gettext

from byceps.services.tournament import (
    tournament_prize_service,
)
from byceps.services.tournament.forms import (
    TournamentPrizeForm,
)
from byceps.services.tournament.models import RuleTemplateBodyFormat
from byceps.services.tournament.tournament_situation import TournamentAction
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.framework.templating import templated
from byceps.util.result import Err, Ok
from byceps.util.views import (
    permission_required,
    redirect_to,
)

from .result_helpers import _get_tournament_or_404, get_party_or_404
from .result_redirects import redirect_unless_allowed
from .wizard_lookups import (
    get_tournament_prize_or_404,
)


_TOURNAMENT_VIEW = '.view'


def _redirect_unless_prizes_may_change(party, tournament):
    return redirect_unless_allowed(
        party.id, tournament, TournamentAction.manage_prizes, tab='prizes'
    )


@permission_required('tournament.manage')
@templated('admin/tournament/prize/create_form')
def tournament_prize_create_form(party_id, tournament_id, erroneous_form=None):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    if (
        refusal := _redirect_unless_prizes_may_change(party, tournament)
    ) is not None:
        return refusal

    form = (
        erroneous_form if erroneous_form is not None else TournamentPrizeForm()
    )

    return {
        'party': party,
        'tournament': tournament,
        'form': form,
    }


@permission_required('tournament.manage')
def tournament_prize_create(party_id, tournament_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    form = TournamentPrizeForm(request.form)
    if not form.validate():
        return tournament_prize_create_form(party.id, tournament.id, form)

    match tournament_prize_service.create_tournament_prize(
        tournament.id,
        form.position.data,
        RuleTemplateBodyFormat(form.body_format.data),
        form.body.data,
    ):
        case Ok(prize):
            flash_success(
                gettext(
                    'Prize for place %(position)s has been created.',
                    position=prize.position,
                )
            )
        case Err(message):
            flash_error(message)
            return tournament_prize_create_form(party.id, tournament.id, form)

    return redirect_to(
        _TOURNAMENT_VIEW,
        party_id=party.id,
        tournament_id=tournament.id,
        tab='prizes',
    )


def register_tournament_prize_create_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/prizes/create',
        'tournament_prize_create_form',
        tournament_prize_create_form,
        methods=['GET'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/prizes',
        'tournament_prize_create',
        tournament_prize_create,
        methods=['POST'],
    )


@permission_required('tournament.manage')
@templated('admin/tournament/prize/update_form')
def tournament_prize_update_form(
    party_id, tournament_id, prize_id, erroneous_form=None
):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    prize = get_tournament_prize_or_404(prize_id)
    if prize.tournament_id != tournament.id:
        abort(404)
    if (
        refusal := _redirect_unless_prizes_may_change(party, tournament)
    ) is not None:
        return refusal

    form = (
        erroneous_form
        if erroneous_form is not None
        else TournamentPrizeForm(
            data={
                'position': prize.position,
                'body_format': prize.body_format.value,
                'body': prize.body,
            }
        )
    )

    return {
        'party': party,
        'tournament': tournament,
        'prize': prize,
        'form': form,
    }


@permission_required('tournament.manage')
def tournament_prize_update(party_id, tournament_id, prize_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    prize = get_tournament_prize_or_404(prize_id)
    if prize.tournament_id != tournament.id:
        abort(404)

    form = TournamentPrizeForm(request.form)
    if not form.validate():
        return tournament_prize_update_form(
            party.id, tournament.id, prize.id, form
        )

    match tournament_prize_service.update_tournament_prize(
        prize.id,
        form.position.data,
        RuleTemplateBodyFormat(form.body_format.data),
        form.body.data,
    ):
        case Ok(updated_prize):
            flash_success(
                gettext(
                    'Prize for place %(position)s has been updated.',
                    position=updated_prize.position,
                )
            )
        case Err(message):
            flash_error(message)
            return tournament_prize_update_form(
                party.id, tournament.id, prize.id, form
            )

    return redirect_to(
        _TOURNAMENT_VIEW,
        party_id=party.id,
        tournament_id=tournament.id,
        tab='prizes',
    )


def register_tournament_prize_update_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/prizes/<uuid:prize_id>/update',
        'tournament_prize_update_form',
        tournament_prize_update_form,
        methods=['GET'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/prizes/<uuid:prize_id>',
        'tournament_prize_update',
        tournament_prize_update,
        methods=['POST'],
    )


@permission_required('tournament.manage')
def tournament_prize_delete(party_id, tournament_id, prize_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    prize = get_tournament_prize_or_404(prize_id)
    if prize.tournament_id != tournament.id:
        abort(404)

    match tournament_prize_service.delete_tournament_prize(prize.id):
        case Ok(_):
            flash_success(
                gettext(
                    'Prize for place %(position)s has been deleted.',
                    position=prize.position,
                )
            )
        case Err(message):
            flash_error(message)

    return redirect_to(
        _TOURNAMENT_VIEW,
        party_id=party.id,
        tournament_id=tournament.id,
        tab='prizes',
    )


def register_tournament_prize_delete_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/prizes/<uuid:prize_id>/delete',
        'tournament_prize_delete',
        tournament_prize_delete,
        methods=['POST'],
    )
