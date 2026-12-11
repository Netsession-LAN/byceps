"""
byceps.services.tournament.tournament_authz
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Who may act as a referee in a tournament.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.authn.session.models import CurrentUser

from .models import TournamentID
from .tournament_admin_service import get_tournament_admin_user_ids


def may_user_referee_tournament(
    user: CurrentUser, tournament_id: TournamentID
) -> bool:
    """Return whether the user may referee the tournament.

    Users with `tournament.manage` referee every tournament. Users with
    `tournament.admin` referee only the tournaments they are assigned to
    as admins.
    """
    if user.has_permission('tournament.manage'):
        return True

    if not user.has_permission('tournament.admin'):
        return False

    return user.id in get_tournament_admin_user_ids(tournament_id)
