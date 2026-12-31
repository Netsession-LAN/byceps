"""
byceps.services.tournament.tournament_settings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Checks and changes of tournament settings shared by creating and updating
a tournament.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.util.result import Err, Ok, Result

from .coin_service import validate_coin_cost
from .dbmodels import (
    DbTournament,
    DbTournamentParticipant,
)
from .models import RegistrationMode, TournamentMode, TournamentStatus
from .participant_state import validate_participant_limit
from .registration_validation import (
    validate_mode_for_registration_mode,
    validate_substitute_count_for_registration_mode,
    validate_team_size_for_registration_mode,
)
from .stage_activation import delete_all_stages_for_tournament
from .tournament_queries import ACTIVE_PARTICIPANT_STATUS_VALUES


@dataclass(frozen=True, kw_only=True)
class TournamentSettings:
    """The settings of a tournament that have to fit together."""

    mode: TournamentMode
    registration_mode: RegistrationMode
    team_size: int | None
    substitute_count: int | None
    participant_limit: int | None
    coin_cost: int


def validate_tournament_settings(settings: TournamentSettings) -> str | None:
    """Return an error message, or `None` if the settings are fine."""
    for result in (
        validate_mode_for_registration_mode(
            mode=settings.mode, registration_mode=settings.registration_mode
        ),
        validate_team_size_for_registration_mode(
            registration_mode=settings.registration_mode,
            team_size=settings.team_size,
        ),
        validate_substitute_count_for_registration_mode(
            registration_mode=settings.registration_mode,
            substitute_count=settings.substitute_count,
        ),
        validate_participant_limit(settings.participant_limit),
        validate_coin_cost(settings.coin_cost),
    ):
        if result.is_err():
            return result.unwrap_err()
    return None


def clean_text(value: str | None) -> str | None:
    """Stripped text, or `None` for nothing."""
    return value.strip() if value else None


def sponsor_logo_url_if_sponsored(
    is_sponsored: bool, sponsor_logo_url: str | None
) -> str | None:
    return (
        sponsor_logo_url.strip() if is_sponsored and sponsor_logo_url else None
    )


@dataclass(frozen=True)
class ModeChanges:
    mode_changed: bool
    registration_mode_changed: bool
    deleted_stage_count: int


def apply_mode_changes(
    db_tournament: DbTournament,
    mode: TournamentMode,
    registration_mode: RegistrationMode,
) -> Result[ModeChanges, str]:
    """Change the tournament mode (deletes the stages) and the registration
    mode; both only in draft, the latter only without active participants."""
    mode_changed = db_tournament.mode != mode.value
    registration_mode_changed = (
        db_tournament.registration_mode != registration_mode.value
    )
    is_draft = db_tournament.status == TournamentStatus.draft.value

    deleted_stage_count = 0
    if mode_changed:
        if not is_draft:
            return Err(
                gettext('The tournament mode can only be changed in draft.')
            )
        deleted_stage_count = delete_all_stages_for_tournament(db_tournament.id)
        db_tournament.mode = mode.value

    if registration_mode_changed:
        if not is_draft:
            return Err(
                gettext('The registration mode can only be changed in draft.')
            )
        if _has_active_participants(db_tournament.id):
            return Err(
                gettext(
                    'The registration mode can only be changed while there are no '
                    'active participants.'
                )
            )
        db_tournament.registration_mode = registration_mode.value

    return Ok(
        ModeChanges(
            mode_changed, registration_mode_changed, deleted_stage_count
        )
    )


def _has_active_participants(tournament_id) -> bool:
    return bool(
        db.session.scalar(
            select(db.func.count(DbTournamentParticipant.id))
            .filter_by(tournament_id=tournament_id)
            .filter(
                DbTournamentParticipant.status.in_(
                    ACTIVE_PARTICIPANT_STATUS_VALUES
                )
            )
        )
    )
