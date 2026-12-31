"""
byceps.services.tournament.tournament_publication
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Publish a tournament that has not started yet – show it on the site and
open its registration – or withdraw that again.

Both only set the two flags the tournament form sets as well;
registrations are kept when the publication is withdrawn.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .models import AuditObject, Tournament, TournamentID, TournamentStatus
from .service_helpers import append_audit_log, db_tournament_to_model
from .tournament_situation import lock_tournament_of_party


def open_registration(
    party_id: PartyID, tournament_id: TournamentID, initiator: User
) -> Result[Tournament, str]:
    """Show the tournament on the site and open its registration."""
    return _set_publication(
        party_id,
        tournament_id,
        initiator,
        published=True,
        action='tournament_registration_opened',
    )


def withdraw_publication(
    party_id: PartyID, tournament_id: TournamentID, initiator: User
) -> Result[Tournament, str]:
    """Hide the tournament from the site and close its registration."""
    return _set_publication(
        party_id,
        tournament_id,
        initiator,
        published=False,
        action='tournament_publication_withdrawn',
    )


def _set_publication(
    party_id: PartyID,
    tournament_id: TournamentID,
    initiator: User,
    *,
    published: bool,
    action: str,
) -> Result[Tournament, str]:
    db_tournament = lock_tournament_of_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    if db_tournament.status != TournamentStatus.draft.value:
        return Err(
            gettext(
                'The publication can only be changed before the tournament '
                'starts.'
            )
        )

    db_tournament.visible_on_site = published
    db_tournament.registration_open = published
    db_tournament.updated_at = datetime.utcnow()

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='tournament', object_id=tournament_id),
        action=action,
        payload={},
        created_at=datetime.utcnow(),
    )
    db.session.commit()

    return Ok(db_tournament_to_model(db_tournament))
