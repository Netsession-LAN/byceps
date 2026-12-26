"""
byceps.services.tournament.tournament_closing
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Checks before a tournament is closed (finished).

Only a running tournament can be completed, and only once something has
been played and every match a participant is in has been decided. A
tournament nobody has played in is canceled instead.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import gettext
from sqlalchemy import exists, func, select

from byceps.database import db
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbTournament, DbTournamentMatch, DbTournamentMatchSlot
from .models import MatchState, TournamentID, TournamentStatus


def validate_can_close(
    db_tournament: DbTournament,
) -> Result[None, str]:
    status_error = _get_status_error(TournamentStatus(db_tournament.status))
    if status_error is not None:
        return Err(status_error)

    if not _has_match_with_participant(db_tournament.id):
        return Err(
            gettext(
                'Nothing has been played yet. Cancel the tournament instead.'
            )
        )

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


def _get_status_error(status: TournamentStatus) -> str | None:
    match status:
        case TournamentStatus.live:
            return None
        case TournamentStatus.closed:
            return gettext('The tournament has already been completed.')
        case TournamentStatus.canceled:
            return gettext('Canceled tournaments cannot be completed.')
        case _:
            return gettext('Only running tournaments can be completed.')


def _has_match_with_participant(tournament_id: TournamentID) -> bool:
    return bool(
        db.session.scalar(
            select(
                exists()
                .where(DbTournamentMatch.tournament_id == tournament_id)
                .where(_has_participant())
            )
        )
    )


def count_open_matches(tournament_id: TournamentID) -> int:
    """Count the matches a participant is in that are not decided yet,
    including those that still wait for the opponent."""
    return db.session.scalar(
        select(func.count())
        .select_from(DbTournamentMatch)
        .filter(DbTournamentMatch.tournament_id == tournament_id)
        .filter(DbTournamentMatch.state != MatchState.completed.value)
        .filter(_has_participant())
    )


def _has_participant():
    return (
        select(DbTournamentMatchSlot.id)
        .where(DbTournamentMatchSlot.match_id == DbTournamentMatch.id)
        .where(DbTournamentMatchSlot.participant_id.is_not(None))
        .exists()
    )
