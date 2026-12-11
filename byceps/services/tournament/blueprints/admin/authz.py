"""
byceps.services.tournament.blueprints.admin.authz
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Access checks of admin routes that referees may use, too.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from functools import wraps

from flask import abort, g

from byceps.services.tournament.tournament_authz import (
    may_user_referee_tournament,
)


def tournament_referee_required(func):
    """Ensure the current user may referee the tournament of the route.

    The route has to take the tournament ID as `tournament_id`.
    """

    @wraps(func)
    def wrapper(*args, **kwargs):
        if not may_user_referee_tournament(g.user, kwargs['tournament_id']):
            abort(403)
        return func(*args, **kwargs)

    return wrapper
