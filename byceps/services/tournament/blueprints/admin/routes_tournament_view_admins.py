"""
byceps.services.tournament.blueprints.admin.routes_tournament_view_admins
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Participant count, tournament admins and the referee rights of the
current user on the tournament detail page (see `routes_tournament_view`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask import g

from byceps.services.party.models import PartyID
from byceps.services.tournament import (
    participant_state,
    tournament_admin_service,
)
from byceps.services.tournament.tournament_authz import (
    may_user_referee_tournament,
)
from byceps.services.user import user_service


def _get_tournament_admin_users(tournament_id: Any) -> list[Any]:
    admin_users_by_id = user_service.get_users_indexed_by_id(
        tournament_admin_service.get_tournament_admin_user_ids(tournament_id)
    )
    return sorted(
        admin_users_by_id.values(),
        key=lambda user: user.screen_name.lower(),
    )


def collect_admin_data(party_id: PartyID, tournament_id: Any) -> dict[str, Any]:
    """Return the number of active participants, the admins and whether
    the current user may referee the tournament.
    """
    return {
        'active_participant_count': (
            participant_state.count_active_participants_for_tournament(
                party_id, tournament_id
            )
        ),
        'tournament_admin_users': _get_tournament_admin_users(tournament_id),
        'can_referee': may_user_referee_tournament(g.user, tournament_id),
    }
