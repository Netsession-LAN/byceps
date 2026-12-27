"""
Permission tables: the situations of the routes that answer a
result – confirm or contest a reported result, contest a completed one.

Before such a cell, the other side of the role's match reports a
result: one that waits for the confirmation, or – for a completed
result – its own win in a stage where the winner reports and completed
results may be contested (contesting a completed result is meant for that mode). In the
solo tournament the opponent `O` reports, or `S` if the role is `O`; in
the team tournament the captain of team `X`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import match_queries, result_service
from byceps.services.tournament.dbmodels import (
    DbTournamentAuditLog,
    DbTournamentMatch,
    DbTournamentStage,
)
from byceps.services.tournament.result_contest import (
    COMPLETED_RESULT_CONTESTABLE_SETTING_KEY,
)
from byceps.services.tournament.result_report_mode import (
    RESULT_REPORT_MODE_WINNER_CAN_REPORT,
)

from tests.helpers import generate_token


PLAYING_MATCH_REPORTED_BY_OTHER_SIDE = 'playing_match_reported_by_other_side'
PLAYING_MATCH_COMPLETED_CONTESTABLE = 'playing_match_completed_contestable'

_ANSWER_SOURCE = 'playing.rst:252-260 (the other side answers; teams: '
_CAPTAIN = 'the captain as when reporting, playing.rst:244-247)'

# endpoint → (situation, source); allowed for the sides of the match
ANSWER_ACTIONS = {
    'confirm_match_result': (
        PLAYING_MATCH_REPORTED_BY_OTHER_SIDE, _ANSWER_SOURCE + _CAPTAIN,
    ),
    'contest_match_result': (
        PLAYING_MATCH_REPORTED_BY_OTHER_SIDE, _ANSWER_SOURCE + _CAPTAIN,
    ),
    'contest_completed_match_result': (
        PLAYING_MATCH_COMPLETED_CONTESTABLE,
        'playing.rst:268-270 (a side contests once; teams: ' + _CAPTAIN,
    ),
}  # fmt: skip


def prepare_answer_situation(world, cast, endpoint: str, kind: str, role):
    """Bring the match of the role into the situation of the cell."""
    if endpoint not in ANSWER_ACTIONS:
        return
    situation = ANSWER_ACTIONS[endpoint][0]
    match = world.matches[kind]
    tournament = world.team if kind == 'team' else world.solo
    key, reporter = _reporter(cast, kind, role)
    if situation == PLAYING_MATCH_COMPLETED_CONTESTABLE:
        let_the_winner_report_contestably(match.stage_id)
    report_own_win(
        (world.party.id, tournament.id),
        match,
        reporter,
        world.participant_ids[key],
    )


def answer_data(endpoint: str, match_id) -> dict[str, str] | None:
    """The form of an answer, about the report version as stored."""
    if endpoint not in ANSWER_ACTIONS:
        return None
    reason = {'reason': 'Wrong points ' + generate_token(6)}
    if endpoint == 'contest_completed_match_result':
        return reason
    version = {'lock_version': str(lock_version(match_id))}
    if endpoint == 'contest_match_result':
        return version | reason
    return version


def _reporter(cast, kind: str, role: str) -> tuple[str, Any]:
    """The other side: its key among the participants, and its user."""
    roles = cast.roles
    if kind == 'team':
        return 'X', cast.players['x1']
    if role == 'opponent_in_same_match':
        return 'S', roles['solo_participant']
    return 'O', roles['opponent_in_same_match']


def report_own_win(where: tuple, match, user, participant_id) -> None:
    """The reporter's own win."""
    slots = match_queries.get_match_slots({match.id})[match.id]
    winner = next(
        s.slot_no for s in slots if s.participant_id == participant_id
    )
    points = {str(slot.slot_no): 1 for slot in slots}
    points[str(winner)] = 2
    party_id, tournament_id = where
    result_service.report_result(
        party_id,
        tournament_id,
        match.id,
        result_service.ResultSubmission(
            actor_user_id=user.id,
            idempotency_key='p8-' + generate_token(),
            winner_slot=winner,
            score={'display': f'{points["1"]}:{points["2"]}', 'slots': points},
        ),
    ).unwrap()


def let_the_winner_report_contestably(stage_id) -> None:
    db_stage = db.session.get(DbTournamentStage, stage_id)
    settings = dict(db_stage.settings_json or {})
    settings[COMPLETED_RESULT_CONTESTABLE_SETTING_KEY] = True
    settings['result_report_mode'] = RESULT_REPORT_MODE_WINNER_CAN_REPORT
    db_stage.settings_json = settings
    db.session.commit()


def lock_version(match_id) -> int:
    db.session.expire_all()
    db_match = db.session.get(DbTournamentMatch, match_id)
    return db_match.lock_version if db_match is not None else -1


# --- admin: take over a report ----------------------------------------------


ACCEPT_REPORT = 'tournament_admin.match_report_accept'


def prepare_report_to_accept(world, cast, endpoint: str) -> None:
    """The captain of the first team reports in the match of the own and
    of the other tournament; the IDs of the reports go to the routes."""
    if endpoint != ACCEPT_REPORT:
        return
    for ids in (world.ids, world.other_ids):
        match = db.session.get(DbTournamentMatch, ids['match_id'])
        report_own_win(
            (world.party.id, ids['tournament_id']),
            match,
            cast.players['x1'],
            ids['participant_id'],
        )
        ids['report_id'] = latest_report_id(match.id)


def latest_report_id(match_id):
    return db.session.scalar(
        select(DbTournamentAuditLog.id)
        .filter_by(
            object_type='match', object_id=match_id, action='result_reported'
        )
        .order_by(DbTournamentAuditLog.created_at.desc())
        .limit(1)
    )
