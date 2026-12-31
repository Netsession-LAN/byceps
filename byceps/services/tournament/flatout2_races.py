"""
byceps.services.tournament.flatout2_races
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

FlatOut 2 rounds: races, hosts and their summaries.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.user.models import UserID

from .dbmodels import (
    DbTournamentMatch,
    DbTournamentParticipant,
    DbTournamentTeamMember,
)
from .flatout2 import get_flatout2_mode_label
from .models import (
    ParticipantID,
)
from .tournament_queries import ACTIVE_PARTICIPANT_STATUS_VALUES


def get_flatout2_round_races(
    match_settings: dict[str, Any],
) -> list[dict[str, str]]:
    if not isinstance(match_settings, dict):
        return []

    raw_round_races = match_settings.get('flatout2_races')
    if not isinstance(raw_round_races, list):
        return []

    normalized_races = []
    for race in raw_round_races:
        normalized_race = _normalize_flatout2_race(race)
        if normalized_race is None:
            continue
        normalized_races.append(normalized_race)

    return normalized_races


def _normalize_flatout2_race(race: Any) -> dict[str, str] | None:
    if not isinstance(race, dict):
        return None
    mode = _clean_flatout2_race_text(race.get('mode')) or 'single_race'
    track = _clean_flatout2_race_text(race.get('track'))
    vehicle = _clean_flatout2_race_text(race.get('vehicle'))
    if not track or not vehicle:
        return None
    return {'mode': mode, 'track': track, 'vehicle': vehicle}


def _clean_flatout2_race_text(value: Any) -> str:
    return str(value or '').strip()


def get_match_host_participant_id(
    db_match: DbTournamentMatch,
) -> ParticipantID | None:
    raw_value = (db_match.settings_json or {}).get('host_participant_id')
    if not raw_value:
        return None

    try:
        return ParticipantID(UUID(str(raw_value)))
    except TypeError, ValueError:
        return None


def get_selected_host_user_ids(
    db_match: DbTournamentMatch,
) -> set[UserID]:
    participant_id = get_match_host_participant_id(db_match)
    if participant_id is None:
        return set()

    db_participant = db.session.get(DbTournamentParticipant, participant_id)
    if (
        db_participant is None
        or db_participant.status not in ACTIVE_PARTICIPANT_STATUS_VALUES
    ):
        return set()

    user_ids = {
        db_participant.user_id,
        db_participant.manager_user_id,
    } - {None}
    user_ids.update(
        db.session.scalars(
            select(DbTournamentTeamMember.user_id).filter_by(
                participant_id=participant_id
            )
        ).all()
    )
    return user_ids


def build_flatout2_round_race_lines(payload: dict[str, Any]) -> list[str]:
    raw_races = payload.get('flatout2_round_races')
    if not isinstance(raw_races, list):
        return []

    lines = []
    for index, race in enumerate(raw_races, start=1):
        normalized_race = _normalize_flatout2_race(race)
        if normalized_race is None:
            continue
        mode = normalized_race['mode']
        track = normalized_race['track']
        vehicle = normalized_race['vehicle']
        lines.append(
            f'{index}. {get_flatout2_mode_label(mode)} / {track} / {vehicle}'
        )
    return lines


def build_flatout2_first_race_summary(payload: dict[str, Any]) -> str:
    race_lines = build_flatout2_round_race_lines(payload)
    if not race_lines:
        return ''

    return gettext('First race: %(race)s', race=race_lines[0][3:])
