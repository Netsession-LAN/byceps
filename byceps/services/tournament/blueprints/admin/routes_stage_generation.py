"""
byceps.services.tournament.blueprints.admin.routes_stage_generation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Route to generate the matches of a stage (see `routes_stage_management`);
the form is part of the tab "Seeding" (see `seeding_tab`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask import render_template, request

from byceps.services.party.models import Party
from byceps.services.tournament.stage_drawn import (
    is_main_stage_seeding_locked,
)
from byceps.services.tournament.blueprints.admin.result_helpers import (
    _get_tournament_or_404,
    get_party_or_404,
    get_stage_or_404,
)
from byceps.services.tournament.blueprints.admin.routes_tournament_view import (
    build_view_context,
)
from byceps.services.tournament.blueprints.admin.stage_builder_flatout2_generation import (
    is_flatout2_stage_type,
)
from byceps.services.tournament.blueprints.admin.stage_generation_common import (
    ErroneousGenerationInput,
    get_generation_block_redirect,
    StageGenerationRequest,
)
from byceps.services.tournament.blueprints.admin.stage_generation_flatout2_submit import (
    generate_flatout2_stage_matches,
)
from byceps.services.tournament.blueprints.admin.stage_generation_submit import (
    generate_stage_matches_from_form,
)
from byceps.util.views import permission_required


@permission_required('tournament.manage')
def stage_generate(party_id, tournament_id, stage_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    stage = get_stage_or_404(party.id, tournament.id, stage_id)
    return _generate_stage(party, tournament, stage, stage_id)


def render_seeding_tab(
    party_id,
    tournament_id,
    stage_id,
    *,
    erroneous: ErroneousGenerationInput,
):
    """Show the tab "Seeding" again with the posted values."""
    party = get_party_or_404(party_id)
    context = build_view_context(
        party,
        tournament_id,
        'seeding',
        seeding_stage_id=stage_id,
        seeding_erroneous=erroneous,
    )
    return render_template('admin/tournament/view.html', **context)


def register_stage_generation_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/stages/<uuid:stage_id>/generate',
        'stage_generate',
        stage_generate,
        methods=['POST'],
    )


def _generate_stage(
    party: Party,
    tournament: Any,
    stage: Any,
    stage_id: Any,
) -> Any:
    erroneous_flatout2_generation_form = (
        request.form if is_flatout2_stage_type(stage.type) else None
    )
    redirect_response = get_generation_block_redirect(party, tournament, stage)
    if redirect_response is not None:
        return redirect_response

    is_locked_auto_seeding = is_main_stage_seeding_locked(stage)

    generation = StageGenerationRequest(
        party=party,
        tournament=tournament,
        stage=stage,
        stage_id=stage_id,
        erroneous_flatout2_generation_form=erroneous_flatout2_generation_form,
        render_form=render_seeding_tab,
    )
    if is_flatout2_stage_type(stage.type):
        return generate_flatout2_stage_matches(generation)

    return generate_stage_matches_from_form(generation, is_locked_auto_seeding)
