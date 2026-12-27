"""
byceps.services.tournament.late_registration.hooks
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What late registration changes in the tournament core, through its
extension points. For a tournament without late registration, every
hook leaves the decision to the core.

- While the tournament runs, admins may add and remove participants
    until its field has been drawn.
- Until then, players register and withdraw on the site, too; once the
    check-in has ended, only admins add participants.
- A participant added after the check-in has ended counts as checked
    in.

The participant limit, the coins and the rules of the team rosters
apply as before. The switch of a tournament is deleted with it (by the
foreign key of its table).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext

from byceps.database import db
from byceps.services.tournament.checkin_windows import CheckinWindow
from byceps.services.tournament.dbmodels import DbTournamentParticipant
from byceps.services.tournament.models import (
    ParticipantID,
    StageID,
    Tournament,
    TournamentStatus,
)
from byceps.services.tournament.registration_window import (
    RegistrationAction,
)
from byceps.util.result import Err, Ok, Result

from . import late_registration_queries


def decide_field_change(
    tournament: Tournament, _participant_id: ParticipantID | None
) -> bool | None:
    """While the tournament runs, its field may change until it has
    been drawn."""
    if not _is_running_with_late_registration(tournament):
        return None

    return not late_registration_queries.is_field_drawn(tournament.id)


def decide_registration_window(
    tournament: Tournament, action: RegistrationAction, now: datetime
) -> Result[None, str] | None:
    """While the tournament runs and its field has not been drawn,
    players register (until the check-in has ended) and withdraw."""
    if not late_registration_queries.is_open(tournament):
        return None

    if (
        action == RegistrationAction.enter
        and late_registration_queries.has_checkin_ended(tournament, now)
    ):
        return Err(
            gettext(
                'The check-in has ended. Please ask the tournament admins '
                'to add you.'
            )
        )

    return Ok(None)


def resolve_checkin_window(
    tournament: Tournament,
    _stage_id: StageID | None,
    participant_id: ParticipantID | None,
) -> CheckinWindow | None:
    """A participant added after the check-in has ended has no check-in
    to do: it counts as checked in."""
    close_at = tournament.checkin_close_at
    if (
        participant_id is None
        or close_at is None
        or not late_registration_queries.is_in_effect(tournament.id)
    ):
        return None

    db_participant = db.session.get(DbTournamentParticipant, participant_id)
    if db_participant is None or db_participant.created_at <= close_at:
        return None

    return CheckinWindow(open_at=None, close_at=None)


def _is_running_with_late_registration(tournament: Tournament) -> bool:
    return tournament.status == TournamentStatus.live and (
        late_registration_queries.is_in_effect(tournament.id)
    )
