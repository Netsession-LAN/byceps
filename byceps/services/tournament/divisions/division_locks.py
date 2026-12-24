"""
byceps.services.tournament.divisions.division_locks
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Lock a division for a change: the tournament first (exclusively, like
any change of its field), then the division row.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.locks import lock_row
from byceps.services.tournament.models import TournamentID
from byceps.services.tournament.tournament_situation import (
    lock_tournament_for,
    TournamentAction,
)
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbTournamentDivision
from .models import DivisionID


def lock_division_of_tournament(
    party_id: PartyID,
    tournament_id: TournamentID,
    division_id: DivisionID,
    action: TournamentAction,
) -> Result[DbTournamentDivision, str]:
    """Lock the tournament exclusively, then the division, and check
    the action. Rolls back if refused."""
    lock_result = lock_tournament_for(party_id, tournament_id, action)
    if lock_result.is_err():
        db.session.rollback()
        return Err(lock_result.unwrap_err())

    db_division = lock_row(DbTournamentDivision, division_id)
    if db_division is None or db_division.tournament_id != tournament_id:
        db.session.rollback()
        return Err(gettext('Unknown division.'))

    return Ok(db_division)
