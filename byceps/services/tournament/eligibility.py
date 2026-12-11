"""
byceps.services.tournament.eligibility
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Who may take part in a party's tournaments.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from byceps.services.party.models import PartyID
from byceps.services.ticketing import ticket_service
from byceps.services.user.models import UserID
from byceps.util.result import Err, Ok, Result


def validate_user_uses_ticket_for_party(
    user_id: UserID, party_id: PartyID
) -> Result[None, str]:
    """Players must use a ticket for the party – also when an admin adds
    them to a tournament or team."""
    if ticket_service.uses_any_ticket_for_party(user_id, party_id):
        return Ok(None)

    return Err(
        gettext(
            'Registering for a tournament requires a ticket for this party '
            'that is assigned to you.'
        )
    )
