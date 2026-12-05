"""
byceps.services.tournament.blueprints.admin.routes_participants_matches
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from byceps.services.tournament.blueprints.admin.routes_matches_edit import (
    register_match_schedule_dispute_routes,
    register_match_slot_host_routes,
    register_match_walkover_routes,
)
from byceps.services.tournament.blueprints.admin.routes_match_slots import (
    register_match_slots_routes,
)
from byceps.services.tournament.blueprints.admin.routes_match_takeover import (
    register_match_takeover_routes,
)
from byceps.services.tournament.blueprints.admin.routes_participants_entries import (
    register_participant_add_routes,
    register_participant_removal_routes,
    register_participant_seed_status_routes,
)
from byceps.services.tournament.blueprints.admin.routes_participants_match_result import (
    find_match,
    get_match_stage,
    is_ffa_result_stage,
    set_ffa_result,
    set_two_slot_result,
)
from byceps.services.tournament.blueprints.admin.routes_participants_teams import (
    register_team_captain_routes,
    register_team_create_routes,
    register_team_member_routes,
)
from byceps.util.framework.flash import flash_error

from .authz import tournament_referee_required
from .result_helpers import (
    _get_tournament_or_404,
    get_party_or_404,
)
from .result_redirects import (
    redirect_to_match_or_tournament_view,
)


def register(blueprint):
    register_participant_add_routes(blueprint)
    register_team_create_routes(blueprint)
    register_team_member_routes(blueprint)
    register_team_captain_routes(blueprint)
    register_participant_seed_status_routes(blueprint)
    register_participant_removal_routes(blueprint)
    register_match_slot_host_routes(blueprint)
    register_match_slots_routes(blueprint)

    @blueprint.post(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/matches/<uuid:match_id>/result'
    )
    @tournament_referee_required
    def match_set_result(party_id, tournament_id, match_id):
        party = get_party_or_404(party_id)
        tournament = _get_tournament_or_404(party.id, tournament_id)

        match = find_match(party.id, tournament.id, match_id)
        if match is None:
            flash_error(gettext('Unknown match.'))
            return redirect_to_match_or_tournament_view(
                party.id, tournament.id, match_id
            )

        stage = get_match_stage(party.id, tournament.id, match)
        if is_ffa_result_stage(stage):
            return set_ffa_result(
                party.id, tournament.id, match_id, match, stage
            )

        return set_two_slot_result(party.id, tournament.id, match_id)

    register_match_walkover_routes(blueprint)
    register_match_schedule_dispute_routes(blueprint)
    register_match_takeover_routes(blueprint)
