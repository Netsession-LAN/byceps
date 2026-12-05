"""
byceps.services.tournament.match_queries
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Matches, their slots and timeline (read-only).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Sequence
from dataclasses import replace
from typing import Any

from sqlalchemy import or_, select

from byceps.database import db
from byceps.services.party.models import PartyID

from .dbmodels import (
    DbTournament,
    DbTournamentAuditLog,
    DbTournamentMatch,
    DbTournamentMatchSlot,
)
from .models import (
    Match,
    MatchID,
    MatchSlot,
    MatchState,
    ParticipantID,
    TournamentID,
    TournamentStatus,
)
from .participant_state import (
    calculate_match_state_for_slots,
    get_participant_status_value_by_participant_id_for_slots,
)
from .service_helpers import (
    db_match_slot_to_model,
    db_match_to_model,
)
from .tournament_queries import (
    find_db_tournament_for_party,
)


def get_matches_for_tournament(
    party_id: PartyID,
    tournament_id: TournamentID,
    *,
    only_open: bool = False,
) -> list[Match]:
    matches, _ = get_matches_and_slots_for_tournament(party_id, tournament_id)
    if only_open:
        matches = _select_open_tournament_matches(matches)

    return matches


def get_matches_and_slots_for_tournament(
    party_id: PartyID, tournament_id: TournamentID
) -> tuple[list[Match], dict[MatchID, list[MatchSlot]]]:
    """Return the tournament's matches and their slots by match ID.

    The slots are loaded once and used for both.
    """
    db_tournament = find_db_tournament_for_party(party_id, tournament_id)
    if db_tournament is None:
        return [], {}

    db_matches = db.session.scalars(
        select(DbTournamentMatch)
        .filter_by(tournament_id=tournament_id)
        .order_by(
            DbTournamentMatch.round_no.asc(),
            DbTournamentMatch.match_no.asc(),
        )
    ).all()

    db_slots = _get_db_slots_for_matches(
        [db_match.id for db_match in db_matches]
    )
    slots_by_match_id = _group_tournament_slots_by_match_id(db_slots)

    participant_status_value_by_participant_id = (
        get_participant_status_value_by_participant_id_for_slots(db_slots)
    )

    matches = [
        _db_match_to_model_with_effective_state(
            item,
            tournament_status=db_tournament.status,
            db_match_slots=slots_by_match_id.get(item.id, []),
            participant_status_value_by_participant_id=participant_status_value_by_participant_id,
        )
        for item in db_matches
    ]

    return matches, _db_slots_to_models_by_match_id(slots_by_match_id)


def _get_db_slots_for_matches(
    match_ids: Collection[MatchID],
) -> Sequence[DbTournamentMatchSlot]:
    return db.session.scalars(
        select(DbTournamentMatchSlot)
        .filter(DbTournamentMatchSlot.match_id.in_(match_ids))
        .order_by(
            DbTournamentMatchSlot.match_id.asc(),
            DbTournamentMatchSlot.slot_no.asc(),
        )
    ).all()


def _db_slots_to_models_by_match_id(
    db_slots_by_match_id: dict[MatchID, list[DbTournamentMatchSlot]],
) -> dict[MatchID, list[MatchSlot]]:
    return {
        match_id: [db_match_slot_to_model(db_slot) for db_slot in db_slots]
        for match_id, db_slots in db_slots_by_match_id.items()
    }


def _group_tournament_slots_by_match_id(
    db_slots: Sequence[DbTournamentMatchSlot],
) -> dict[MatchID, list[DbTournamentMatchSlot]]:
    slots_by_match_id: dict[MatchID, list[DbTournamentMatchSlot]] = defaultdict(
        list
    )
    for db_slot in db_slots:
        slots_by_match_id[db_slot.match_id].append(db_slot)
    return slots_by_match_id


def _select_open_tournament_matches(matches: list[Match]) -> list[Match]:
    return [
        match
        for match in matches
        if match.state
        in {
            MatchState.ready,
            MatchState.in_progress,
            MatchState.pending_confirmation,
            MatchState.needs_admin_review,
        }
    ]


def get_open_matches_for_party(party_id: PartyID) -> list[Match]:
    """Return the open matches of the party's live tournaments that are
    visible on the site."""
    db_matches = _get_open_db_matches_of_live_tournaments(party_id)
    if not db_matches:
        return []

    db_slots = _get_db_slots_for_matches(
        [db_match.id for db_match in db_matches]
    )
    slots_by_match_id = _group_tournament_slots_by_match_id(db_slots)

    participant_status_value_by_participant_id = (
        get_participant_status_value_by_participant_id_for_slots(db_slots)
    )

    matches = [
        _db_match_to_model_with_effective_state(
            db_match,
            tournament_status=TournamentStatus.live.value,
            db_match_slots=slots_by_match_id.get(db_match.id, []),
            participant_status_value_by_participant_id=participant_status_value_by_participant_id,
        )
        for db_match in db_matches
    ]
    return _select_open_tournament_matches(matches)


def _get_open_db_matches_of_live_tournaments(
    party_id: PartyID,
) -> Sequence[DbTournamentMatch]:
    stmt = (
        select(DbTournamentMatch)
        .join(
            DbTournament,
            DbTournamentMatch.tournament_id == DbTournament.id,
        )
        .filter(DbTournament.party_id == party_id)
        .filter(DbTournament.status == TournamentStatus.live.value)
        .filter(DbTournament.visible_on_site.is_(True))
        .filter(
            DbTournamentMatch.state.in_(
                [
                    MatchState.ready.value,
                    MatchState.in_progress.value,
                    MatchState.pending_confirmation.value,
                    MatchState.needs_admin_review.value,
                ]
            )
        )
        .order_by(DbTournamentMatch.scheduled_at.asc().nullslast())
    )
    return db.session.scalars(stmt).all()


def find_match_for_tournament(
    party_id: PartyID, tournament_id: TournamentID, match_id: MatchID
) -> Match | None:
    db_tournament = find_db_tournament_for_party(party_id, tournament_id)
    if db_tournament is None:
        return None

    db_match = db.session.scalar(
        select(DbTournamentMatch).filter_by(
            id=match_id,
            tournament_id=tournament_id,
        )
    )
    if db_match is None:
        return None

    db_match_slots = db.session.scalars(
        select(DbTournamentMatchSlot)
        .filter_by(match_id=match_id)
        .order_by(DbTournamentMatchSlot.slot_no.asc())
    ).all()
    participant_status_value_by_participant_id = (
        get_participant_status_value_by_participant_id_for_slots(db_match_slots)
    )

    return _db_match_to_model_with_effective_state(
        db_match,
        tournament_status=db_tournament.status,
        db_match_slots=db_match_slots,
        participant_status_value_by_participant_id=participant_status_value_by_participant_id,
    )


def get_match_slots_for_match(match_id: MatchID) -> list[MatchSlot]:
    db_slots = db.session.scalars(
        select(DbTournamentMatchSlot)
        .filter_by(match_id=match_id)
        .order_by(DbTournamentMatchSlot.slot_no.asc())
    ).all()
    return [db_match_slot_to_model(item) for item in db_slots]


def get_match_timeline_entries(
    party_id: PartyID,
    tournament_id: TournamentID,
    match_id: MatchID,
) -> list[dict[str, Any]]:
    if find_db_tournament_for_party(party_id, tournament_id) is None:
        return []

    db_match = db.session.get(DbTournamentMatch, match_id)
    if db_match is None:
        return []

    db_entries = _get_match_timeline_audit_log_entries(tournament_id, db_match)

    return [
        {
            'id': entry.id,
            'actor_user_id': entry.actor_user_id,
            'action': entry.action,
            'payload': dict(entry.payload_json or {}),
            'created_at': entry.created_at,
        }
        for entry in db_entries
        if entry.action != 'chat_message_posted'
    ]


def _get_match_timeline_audit_log_entries(
    tournament_id: TournamentID, db_match: DbTournamentMatch
) -> Sequence[DbTournamentAuditLog]:
    match_id = db_match.id
    # Tournament events only from the match's lifetime: "tournament is
    # live" usually happened before the match existed.
    return db.session.scalars(
        select(DbTournamentAuditLog)
        .filter(
            or_(
                (
                    (DbTournamentAuditLog.object_type == 'match')
                    & (DbTournamentAuditLog.object_id == match_id)
                ),
                (
                    (DbTournamentAuditLog.object_type == 'tournament')
                    & (DbTournamentAuditLog.object_id == tournament_id)
                    & (DbTournamentAuditLog.created_at >= db_match.created_at)
                    & DbTournamentAuditLog.action.in_(
                        [
                            'tournament_published',
                            'tournament_closed',
                            'tournament_canceled',
                        ]
                    )
                ),
            )
        )
        .order_by(DbTournamentAuditLog.created_at.asc())
    ).all()


def get_match_slots(match_ids: set[MatchID]) -> dict[MatchID, list[MatchSlot]]:
    if not match_ids:
        return {}

    db_slots = _get_db_slots_for_matches(match_ids)
    return _db_slots_to_models_by_match_id(
        _group_tournament_slots_by_match_id(db_slots)
    )


def _db_match_to_model_with_effective_state(
    db_match: DbTournamentMatch,
    *,
    tournament_status: str,
    db_match_slots: list[DbTournamentMatchSlot],
    participant_status_value_by_participant_id: dict[ParticipantID, str],
) -> Match:
    match = db_match_to_model(db_match)
    if match.state in {MatchState.pending, MatchState.ready}:
        effective_state = calculate_match_state_for_slots(
            tournament_status=tournament_status,
            db_match_slots=db_match_slots,
            participant_status_value_by_participant_id=participant_status_value_by_participant_id,
        )
        if effective_state != match.state:
            return replace(match, state=effective_state)

    return match
