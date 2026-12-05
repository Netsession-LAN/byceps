"""
byceps.services.tournament.blueprints.admin.routes_stage_form
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Routes to create and update a single stage with the stage form (see
`routes_stage_management`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from byceps.services.tournament.blueprints.admin.result_helpers import (
    _get_tournament_or_404,
    get_party_or_404,
    get_stage_or_404,
)
from byceps.services.tournament.blueprints.admin.result_redirects import (
    redirect_to_related_tournament_view,
)
from byceps.services.tournament.blueprints.admin.routes_stage_form_helpers import (
    build_default_stage_create_form,
    build_default_stage_update_form,
    build_posted_stage_form,
    build_update_generation_summary,
    create_stage_from_form,
    earlier_source_stages,
    stage_type_or_none,
    update_stage_from_form,
)
from byceps.services.tournament.blueprints.admin.routes_stage_participant_source_form import (
    apply_posted_participant_source,
    default_participant_source,
    participant_source_context,
    participant_source_from_settings,
)
from byceps.services.tournament.blueprints.admin.stage_builder_stage_form_data import (
    get_ffa_placement_points_row_count,
)
from byceps.services.tournament.blueprints.admin.stage_builder_stage_meta import (
    build_stage_builder_meta,
)
from byceps.services.tournament.stage_change_rules import (
    get_stage_change_refusal,
)
from byceps.services.tournament.tournament_queries import (
    get_stages_for_tournament,
)
from byceps.services.tournament.tournament_situation import (
    check_action,
    TournamentAction,
)
from byceps.util.framework.flash import flash_error
from byceps.util.framework.templating import templated
from byceps.util.result import Err
from byceps.util.views import permission_required


def _refuse_adding(party, tournament):
    """Redirect with the reason unless stages may be added now."""
    situation_check = check_action(
        tournament.status, TournamentAction.add_or_delete_stage
    )
    if situation_check.is_ok():
        return None

    flash_error(situation_check.unwrap_err())
    return redirect_to_related_tournament_view(party.id, tournament.id)


def _refuse_change(party, tournament, stage):
    """Redirect with the reason unless the stage may be changed now."""
    change_refusal = get_stage_change_refusal(
        tournament.status, tournament.id, stage.id, stage.settings
    )
    if change_refusal is None:
        return None

    flash_error(change_refusal)
    return redirect_to_related_tournament_view(party.id, tournament.id)


@permission_required('tournament.manage')
@templated('admin/tournament/stage/create_form')
def stage_create_form(party_id, tournament_id, erroneous_form=None):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    if (refusal := _refuse_adding(party, tournament)) is not None:
        return refusal

    form = (
        erroneous_form
        if erroneous_form is not None
        else build_default_stage_create_form(tournament)
    )
    stages = get_stages_for_tournament(party.id, tournament.id)
    source = default_participant_source()
    if erroneous_form is not None:
        source = apply_posted_participant_source(source)

    return {
        'party': party,
        'tournament': tournament,
        'form': form,
        'placement_points_row_count': get_ffa_placement_points_row_count(
            tournament,
            form,
            stage_type=stage_type_or_none(form.type.data),
        ),
        'show_participant_source_settings': True,
        **participant_source_context(source),
        'available_source_stages': stages,
    }


@permission_required('tournament.manage')
def stage_create(party_id, tournament_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    if (refusal := _refuse_adding(party, tournament)) is not None:
        return refusal

    form = build_posted_stage_form(tournament)
    if not form.validate():
        flash_error(gettext('Invalid stage data.'))
        return stage_create_form(party.id, tournament.id, form)

    match create_stage_from_form(party, tournament, form):
        case Err(message):
            flash_error(message)
            return stage_create_form(party.id, tournament.id, form)

    return redirect_to_related_tournament_view(party.id, tournament.id)


def register_stage_create_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/stages/create',
        'stage_create_form',
        stage_create_form,
        methods=['GET'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/stages',
        'stage_create',
        stage_create,
        methods=['POST'],
    )


@permission_required('tournament.manage')
@templated('admin/tournament/stage/update_form')
def stage_update_form(party_id, tournament_id, stage_id, erroneous_form=None):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    stage = get_stage_or_404(party.id, tournament.id, stage_id)
    if (refusal := _refuse_change(party, tournament, stage)) is not None:
        return refusal

    stage_builder_meta = build_stage_builder_meta(stage)
    stage_builder_generation_summary = build_update_generation_summary(
        party, tournament, stage, stage_builder_meta
    )

    form = (
        erroneous_form
        if erroneous_form is not None
        else build_default_stage_update_form(tournament, stage)
    )

    stages = get_stages_for_tournament(party.id, tournament.id)
    available_source_stages = earlier_source_stages(stages, stage)

    source = participant_source_from_settings(stage.settings)
    if erroneous_form is not None:
        source = apply_posted_participant_source(source)

    return {
        'party': party,
        'tournament': tournament,
        'stage': stage,
        'form': form,
        'placement_points_row_count': get_ffa_placement_points_row_count(
            tournament,
            form,
            stage_type=stage.type,
            existing_settings=stage.settings,
        ),
        'show_participant_source_settings': True,
        **participant_source_context(source),
        'available_source_stages': available_source_stages,
        'stage_builder_meta': stage_builder_meta,
        'stage_builder_generation_summary': stage_builder_generation_summary,
    }


@permission_required('tournament.manage')
def stage_update(party_id, tournament_id, stage_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    stage = get_stage_or_404(party.id, tournament.id, stage_id)
    if (refusal := _refuse_change(party, tournament, stage)) is not None:
        return refusal

    form = build_posted_stage_form(tournament)
    if not form.validate():
        flash_error(gettext('Invalid stage data.'))
        return stage_update_form(party.id, tournament.id, stage_id, form)

    match update_stage_from_form(party, tournament, stage, stage_id, form):
        case Err(message):
            flash_error(message)
            return stage_update_form(party.id, tournament.id, stage_id, form)

    return redirect_to_related_tournament_view(party.id, tournament.id)


def register_stage_update_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/stages/<uuid:stage_id>/update',
        'stage_update_form',
        stage_update_form,
        methods=['GET'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/stages/<uuid:stage_id>/update',
        'stage_update',
        stage_update,
        methods=['POST'],
    )
