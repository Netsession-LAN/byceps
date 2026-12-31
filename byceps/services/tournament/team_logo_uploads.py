"""
byceps.services.tournament.team_logo_uploads
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Team logos uploaded by players. The permission is checked *before* the file
is stored, so nobody can drop files on the server through a team form they
are not allowed to use.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Result

from .logo_service import upload_logo_image
from .models import (
    LogoUpload,
    ParticipantID,
    RegistrationMode,
    Tournament,
    TournamentID,
)
from .team_captain_service import find_managed_team_for_user
from .tourney_registration_checks import validate_user_can_enter_tournament


def upload_logo_for_new_team(
    party_id: PartyID,
    tournament: Tournament,
    user: User,
    logo_upload: LogoUpload,
) -> Result[str, str]:
    if tournament.registration_mode == RegistrationMode.solo:
        return Err(gettext('This tournament only allows solo registrations.'))
    entry_error = validate_user_can_enter_tournament(
        tournament, user.id, check_capacity=True
    )
    if entry_error is not None:
        return Err(entry_error)
    return upload_logo_image(
        party_id,
        user,
        logo_upload.stream,
        label=logo_upload.label,
        original_filename=logo_upload.original_filename,
    )


def upload_logo_for_managed_team(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    user: User,
    logo_upload: LogoUpload,
) -> Result[str, str]:
    team = find_managed_team_for_user(party_id, tournament_id, user.id)
    if team is None or team.id != participant_id:
        return Err(
            gettext('Team not found, or you are not allowed to manage it.')
        )
    return upload_logo_image(
        party_id,
        user,
        logo_upload.stream,
        label=logo_upload.label,
        original_filename=logo_upload.original_filename,
    )
