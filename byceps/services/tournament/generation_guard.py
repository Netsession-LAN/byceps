"""
byceps.services.tournament.generation_guard
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Generating the matches of a phase replaces its existing matches – with
their results, chats and report receipts. That is refused once a result
was reported in the phase, for closed or canceled tournaments, and
before the check-in window has ended.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from byceps.database import db

from . import checkin_service
from .dbmodels import DbTournament
from .models import Stage, StageID, Tournament, TournamentStatus
from .service_helpers import db_tournament_to_model
from .stage_service import stage_has_reported_results


def check_generation_allowed(
    tournament: Tournament, stage_id: StageID
) -> str | None:
    """Return why the matches of the phase must not be (re)generated, or
    None."""
    if tournament.status in {
        TournamentStatus.closed,
        TournamentStatus.canceled,
    }:
        return gettext(
            'Completed or canceled tournaments cannot be regenerated.'
        )
    if stage_has_reported_results(tournament.id, stage_id):
        return gettext(
            'This stage already has reported results. Regenerating would '
            'delete them; delete the results first if necessary.'
        )
    return checkin_service.check_generation_allowed(tournament, stage_id)


def check_generation_allowed_for_stage(stage: Stage) -> str | None:
    """Like `check_generation_allowed`, loading the stage's tournament."""
    db_tournament = db.session.get(DbTournament, stage.tournament_id)
    if db_tournament is None:
        return None
    return check_generation_allowed(
        db_tournament_to_model(db_tournament), stage.id
    )
