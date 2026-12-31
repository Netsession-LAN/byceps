"""
Lifecycle driver: one entrant drops out – withdraws before the start,
is removed by the admin after the start (before or after an own
match), is disqualified, or the tournament is canceled.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    match_queries,
    participant_admin_service,
    registration_service,
    tournament_lifecycle_service,
    tournament_queries,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchResult,
)
from byceps.services.tournament.models import (
    MatchState,
    ParticipantDisqualification,
)

from .cases import (
    CANCELED,
    DISQUALIFIED,
    REMOVED_AFTER_OWN_MATCH,
    REMOVED_BEFORE_OWN_MATCH,
    WITHDRAWN_BEFORE_START,
)
from .world import Entrant, World


def withdraw_before_start(world: World) -> None:
    """The last ready entrant withdraws while the tournament is a
    draft."""
    if world.case.switches.dropout != WITHDRAWN_BEFORE_START:
        return
    ready = [entrant for entrant in world.entrants if entrant.ready]
    if not ready:
        return
    entrant = ready[-1]
    result = registration_service.deregister_user(
        world.party_id, world.tournament_id, entrant.manager
    )
    if result.is_err():
        world.note_error('unregister', result.unwrap_err())
        return
    entrant.dropout = WITHDRAWN_BEFORE_START
    world.dropout_done = True


def apply_dropout(world: World) -> bool:
    """Apply a dropout during the tournament once its moment has come;
    return `True` if something happened."""
    kind = world.case.switches.dropout
    if world.dropout_done or kind not in _DURING_PLAY:
        return False
    return _DURING_PLAY[kind](world)


# --- moments ------------------------------------------------------------


def _before_own_match(world: World) -> bool:
    match_rows = _real_matches(world)
    played = {pid for m, ids in match_rows if _is_completed(m) for pid in ids}
    for match, ids in match_rows:
        if match.state != MatchState.ready.value:
            continue
        candidates = [pid for pid in ids if pid not in played]
        if candidates:
            _remove(world, candidates[-1])
            return True
    return False


def _after_own_match(world: World) -> bool:
    """Remove the loser of a match of the first round of the first
    played stage, once that round is complete."""
    first_round = _first_round(world)
    if not first_round or not all(_is_completed(m) for m, _ in first_round):
        return False
    match, ids = first_round[0]
    winner_id = _winner_id(match)
    loser_id = next(pid for pid in ids if pid != winner_id)
    _remove(world, loser_id)
    return True


def _canceled(world: World) -> bool:
    if not any(_is_completed(m) for m, _ in _real_matches(world)):
        return False
    result = tournament_lifecycle_service.cancel_tournament(
        world.party_id, world.tournament_id, world.env.admin
    )
    world.dropout_done = True
    if result.is_err():
        world.note_error('cancel', result.unwrap_err())
        return True
    world.statuses_seen.append('canceled')
    world.canceled_on_purpose = True
    return True


def _remove(world: World, participant_id) -> None:
    kind = world.case.switches.dropout
    entrant = world.entrant_by_participant_id(participant_id)
    result = _drop(world, participant_id, disqualify=kind == DISQUALIFIED)
    world.dropout_done = True
    if result.is_err():
        world.note_error(f'drop out ({kind})', result.unwrap_err())
    elif entrant is not None:
        entrant.dropout = kind


def _drop(world: World, participant_id, *, disqualify: bool):
    if disqualify:
        return participant_admin_service.disqualify_participant(
            world.party_id,
            world.tournament_id,
            participant_id,
            world.env.admin,
            ParticipantDisqualification(
                reason_code='rule_violation', comment='rule violation'
            ),
        )
    return participant_admin_service.remove_participant_by_admin(
        world.party_id,
        world.tournament_id,
        participant_id,
        world.env.admin,
        comment='no longer present',
    )


_DURING_PLAY = {
    REMOVED_BEFORE_OWN_MATCH: _before_own_match,
    DISQUALIFIED: _before_own_match,
    REMOVED_AFTER_OWN_MATCH: _after_own_match,
    CANCELED: _canceled,
}


# --- matches ------------------------------------------------------------


def _real_matches(world: World) -> list[tuple]:
    """The matches with at least two participants, in playing order."""
    matches, slots_by_match_id = (
        match_queries.get_matches_and_slots_for_tournament(
            world.party_id, world.tournament_id
        )
    )
    rows = []
    for match in sorted(matches, key=lambda m: (m.round_no, m.match_no)):
        ids = [
            slot.participant_id
            for slot in slots_by_match_id.get(match.id, [])
            if slot.participant_id is not None
        ]
        if len(ids) >= 2:
            rows.append((db.session.get(DbTournamentMatch, match.id), ids))
    return rows


def _first_round(world: World) -> list[tuple]:
    rows = _real_matches(world)
    if not rows:
        return []
    stage_ids = {match.stage_id for match, _ in rows}
    stages = [
        stage
        for stage in tournament_queries.get_stages_for_tournament(
            world.party_id, world.tournament_id
        )
        if stage.id in stage_ids
    ]
    first_stage = min(stages, key=lambda stage: stage.order_no)
    stage_rows = [(m, ids) for m, ids in rows if m.stage_id == first_stage.id]
    first_round_no = min(m.round_no for m, _ in stage_rows)
    return [(m, ids) for m, ids in stage_rows if m.round_no == first_round_no]


def _is_completed(db_match) -> bool:
    return db_match.state == MatchState.completed.value


def _winner_id(db_match):
    result = db.session.scalar(
        select(DbTournamentMatchResult).filter_by(match_id=db_match.id)
    )
    if result is None or result.winner_slot is None:
        return None
    slots = match_queries.get_match_slots({db_match.id}).get(db_match.id, [])
    return next(
        (s.participant_id for s in slots if s.slot_no == result.winner_slot),
        None,
    )


def dropped_ids(world: World) -> set:
    return {
        entrant.participant_id
        for entrant in world.entrants
        if entrant.dropout is not None
    }


def is_dropped(world: World, participant_id) -> bool:
    entrant: Entrant | None = world.entrant_by_participant_id(participant_id)
    return entrant is not None and entrant.dropout is not None
