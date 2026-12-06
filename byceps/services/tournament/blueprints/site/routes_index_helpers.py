"""
byceps.services.tournament.blueprints.site.routes_index_helpers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Helpers for the views in `routes_index`.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .common import build_public_tournament_status
from .user_state_helpers import build_registration_state


# -------------------------------------------------------------------- #
# index


def build_registration_states_by_tournament_id(
    tournaments, active_participant_counts, user_registered_tournament_ids
) -> dict:
    return {
        tournament.id: build_registration_state(
            tournament,
            active_participant_counts.get(tournament.id, 0),
            tournament.id in user_registered_tournament_ids,
        )
        for tournament in tournaments
    }


def build_public_statuses_by_tournament_id(tournaments) -> dict:
    return {
        tournament.id: build_public_tournament_status(tournament)
        for tournament in tournaments
    }


def build_index_filter_values(status_param, mode_param, game) -> dict:
    return {
        'status_filter': status_param or '',
        'mode_filter': mode_param or '',
        'game_filter': game or '',
    }
