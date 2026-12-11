"""
byceps.services.tournament.tournament_closing
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Checks before a tournament is closed (finished).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import gettext
from sqlalchemy import func, select

from byceps.database import db
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbTournament, DbTournamentMatch
from .models import MatchState, TournamentStatus


# Matches that still wait for players, a confirmation or an admin.
OPEN_MATCH_STATES = frozenset(
    state.value
    for state in (
        MatchState.ready,
        MatchState.in_progress,
        MatchState.pending_confirmation,
        MatchState.needs_admin_review,
        MatchState.disputed,
    )
)


def validate_can_close(
    db_tournament: DbTournament,
) -> Result[None, str]:
    if db_tournament.status == TournamentStatus.closed.value:
        return Err(gettext('The tournament has already been completed.'))

    if db_tournament.status == TournamentStatus.canceled.value:
        return Err(gettext('Canceled tournaments cannot be completed.'))

    open_count = count_open_matches(db_tournament.id)
    if open_count:
        return Err(
            gettext(
                '%(count)s matches are still open. Please enter all '
                'results first (or score the matches as walkovers).',
                count=open_count,
            )
        )

    return Ok(None)


def count_open_matches(tournament_id) -> int:
    return db.session.scalar(
        select(func.count())
        .select_from(DbTournamentMatch)
        .filter(DbTournamentMatch.tournament_id == tournament_id)
        .filter(DbTournamentMatch.state.in_(OPEN_MATCH_STATES))
    )
