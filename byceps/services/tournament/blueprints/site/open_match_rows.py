"""
byceps.services.tournament.blueprints.site.open_match_rows
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Rows of the open matches page.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from flask import g, url_for
from flask_babel import format_datetime, gettext

from byceps.services.tournament.match_queries import (
    get_matches_and_slots_for_tournament,
)
from byceps.services.tournament.registration_validation import (
    get_team_members_for_participants,
)
from byceps.services.tournament.tournament_queries import (
    get_stages_for_tournament,
)
from byceps.services.tournament.tournament_service import (
    get_tournaments_for_party,
)

from .common import get_participants_for_tournament_indexed_by_id
from .match_helpers import build_match_labels
from .match_state_labels import open_class_name, open_label
from .user_state_match_access import (
    format_open_match_participant_name,
    is_match_involving_user,
)


@dataclass(frozen=True, kw_only=True)
class OpenMatchData:
    slots_by_match_id: dict[Any, Any]
    tournaments_by_id: dict[Any, Any]
    stages_by_tournament_id: dict[Any, Any]
    participants_by_id: dict[Any, Any]
    members_by_participant_id: dict[Any, Any]
    match_labels_by_id: dict[Any, Any]


def load_open_match_data(party_id, matches) -> OpenMatchData:
    tournament_ids = {match.tournament_id for match in matches}
    stages_by_tournament_id = build_stages_by_tournament_id(
        party_id, tournament_ids
    )
    match_labels_by_id, tournament_slots_by_match_id = (
        build_open_match_labels_and_slots(
            party_id, tournament_ids, stages_by_tournament_id
        )
    )
    slots_by_match_id = {
        match.id: tournament_slots_by_match_id.get(match.id, [])
        for match in matches
    }
    participant_ids = collect_slot_participant_ids(slots_by_match_id)
    return OpenMatchData(
        slots_by_match_id=slots_by_match_id,
        tournaments_by_id=build_tournaments_by_id(party_id, tournament_ids),
        stages_by_tournament_id=stages_by_tournament_id,
        participants_by_id=get_participants_for_tournament_indexed_by_id(
            party_id, participant_ids
        ),
        members_by_participant_id=get_team_members_for_participants(
            participant_ids
        ),
        match_labels_by_id=match_labels_by_id,
    )


def collect_slot_participant_ids(slots_by_match_id) -> set:
    return {
        slot.participant_id
        for slots in slots_by_match_id.values()
        for slot in slots
        if slot.participant_id
    }


def build_tournaments_by_id(party_id, tournament_ids) -> dict:
    return {
        tournament.id: tournament
        for tournament in get_tournaments_for_party(party_id)
        if tournament.id in tournament_ids
    }


def build_stages_by_tournament_id(party_id, tournament_ids) -> dict:
    return {
        tournament_id: {
            stage.id: stage
            for stage in get_stages_for_tournament(party_id, tournament_id)
        }
        for tournament_id in tournament_ids
    }


def build_open_match_labels_and_slots(
    party_id, tournament_ids, stages_by_tournament_id
) -> tuple[dict, dict]:
    """Label the matches as on the pages of their tournaments, and
    return the slots of all matches of the tournaments.

    The label of a match in a bracket depends on the other matches of the
    bracket, so all matches of the tournaments are taken into account.
    Their slots are loaded once per tournament and also used for the
    open matches.
    """
    match_labels_by_id = {}
    slots_by_match_id = {}
    for tournament_id in tournament_ids:
        tournament_matches, tournament_slots_by_match_id = (
            get_matches_and_slots_for_tournament(party_id, tournament_id)
        )
        match_labels_by_id.update(
            build_match_labels(
                tournament_matches,
                tournament_slots_by_match_id,
                stages_by_tournament_id.get(tournament_id, {}),
            )
        )
        slots_by_match_id.update(tournament_slots_by_match_id)

    return match_labels_by_id, slots_by_match_id


def get_authenticated_current_user_id():
    current_user = getattr(g, 'user', None)
    return (
        current_user.id
        if current_user is not None and current_user.authenticated
        else None
    )


def _is_my_match(current_user_id, slots, data: OpenMatchData) -> bool:
    return current_user_id is not None and is_match_involving_user(
        current_user_id,
        slots,
        participants_by_id=data.participants_by_id,
        members_by_participant_id=data.members_by_participant_id,
    )


def _build_open_match_row(
    match, tournament, slots, data: OpenMatchData, current_user_id
) -> dict:
    stage = data.stages_by_tournament_id.get(match.tournament_id, {}).get(
        match.stage_id
    )
    participant_names = [
        format_open_match_participant_name(
            slot, participants_by_id=data.participants_by_id
        )
        for slot in slots
    ]

    return {
        'match': match,
        'url': url_for(
            'tournament.view_match',
            slug=tournament.slug,
            match_id=match.id,
        ),
        'match_label': data.match_labels_by_id.get(
            match.id, f'{gettext("Match")} #{match.match_no}'
        ),
        'participants_label': ' vs '.join(participant_names),
        'tournament_title': tournament.title,
        'stage_name': stage.name if stage is not None else gettext('Stage'),
        'state_label': open_label(match.state),
        'state_class_name': open_class_name(match.state),
        'scheduled_label': (
            format_datetime(match.scheduled_at, 'short')
            if match.scheduled_at is not None
            else gettext('Not scheduled')
        ),
        'is_my_match': _is_my_match(current_user_id, slots, data),
        'is_scheduled': match.scheduled_at is not None,
    }


def _open_match_row_sort_key(row) -> tuple:
    return (
        not row['is_my_match'],
        row['match'].scheduled_at or datetime.max,
        row['tournament_title'].lower(),
        row['stage_name'].lower(),
        row['match'].round_no,
        row['match'].match_no,
    )


def build_open_match_rows(matches, data: OpenMatchData) -> list[dict]:
    current_user_id = get_authenticated_current_user_id()

    rows = []
    for match in matches:
        tournament = data.tournaments_by_id.get(match.tournament_id)
        if tournament is None:
            continue

        slots = sorted(
            data.slots_by_match_id.get(match.id, []),
            key=lambda slot: slot.slot_no,
        )
        rows.append(
            _build_open_match_row(
                match, tournament, slots, data, current_user_id
            )
        )

    rows.sort(key=_open_match_row_sort_key)
    return rows
