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
from byceps.services.user.models import User, UserID
from byceps.util.result import Err, Ok, Result

from .models import TournamentID
from .participant_state import is_user_already_active_participant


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


def check_user_added_by_other(
    party_id: PartyID, tournament_id: TournamentID, user: User
) -> Result[None, str]:
    """Check a user whom an admin or a captain adds; the messages name
    the user, as they are shown to the one who adds."""
    screen_name = user.screen_name or str(user.id)
    if not ticket_service.uses_any_ticket_for_party(user.id, party_id):
        return Err(
            gettext(
                '%(screen_name)s does not use a ticket for this party, '
                'which registering for a tournament requires.',
                screen_name=screen_name,
            )
        )
    if is_user_already_active_participant(tournament_id, user.id):
        return Err(
            gettext(
                '%(screen_name)s is already actively registered for this '
                'tournament.',
                screen_name=screen_name,
            )
        )
    return Ok(None)
