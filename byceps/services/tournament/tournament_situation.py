"""
byceps.services.tournament.tournament_situation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What may be done to a tournament in its current situation.

The status of a tournament decides which actions are allowed. Once it
has been completed, only results may be corrected, prizes maintained
and the tournament viewed; once it has been canceled, it may only be
viewed and deleted. A refusal names the situation first, as that holds
for every action.

Services ask through `lock_tournament_for` (or, for an action on a
single match, `lock_match_of_tournament`): it locks the tournament row
(see `locks`) and only then checks, so the answer holds until the
transaction ends. An action that happens at the same time waits and is
then refused as it would be if it had come later.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from enum import Enum

from flask_babel import gettext, lazy_gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbTournament, DbTournamentMatch
from .locks import (
    lock_match,
    lock_stage,
    lock_tournament,
    lock_tournament_shared,
)
from .models import MatchID, TournamentID, TournamentStatus


class TournamentAction(Enum):
    change_settings = 'change_settings'
    manage_participants = 'manage_participants'
    manage_prizes = 'manage_prizes'
    # Check a participant in, or take the check-in back (see
    # `checkin_rules`).
    check_in = 'check_in'
    # Add or delete a stage; draft only.
    add_or_delete_stage = 'add_or_delete_stage'
    # Plan the stages with the stage builder; draft only.
    build_stages = 'build_stages'
    # Change a stage; while running only if nothing is drawn in it
    # (see `stage_change_rules`).
    change_stage = 'change_stage'
    generate_matches = 'generate_matches'
    reset_stage = 'reset_stage'
    # Actions on a single match (see `lock_match_of_tournament`).
    report_result = 'report_result'  # by a participant
    # Confirm or contest the opponent's report (see `result_answer`).
    answer_result = 'answer_result'
    enter_result = 'enter_result'  # by an admin, for a match without one
    correct_result = 'correct_result'
    delete_result = 'delete_result'
    set_walkover = 'set_walkover'
    dispute_match = 'dispute_match'
    reschedule_match = 'reschedule_match'
    set_match_host = 'set_match_host'
    post_match_chat = 'post_match_chat'


_DRAFT = frozenset({TournamentStatus.draft})
_LIVE = frozenset({TournamentStatus.live})
_NOT_OVER = frozenset({TournamentStatus.draft, TournamentStatus.live})
_OVER = frozenset({TournamentStatus.canceled, TournamentStatus.closed})

_ALLOWED_STATUSES: dict[TournamentAction, frozenset[TournamentStatus]] = {
    TournamentAction.change_settings: _NOT_OVER,
    TournamentAction.manage_participants: _NOT_OVER,
    TournamentAction.manage_prizes: _NOT_OVER | {TournamentStatus.closed},
    TournamentAction.check_in: _NOT_OVER,
    TournamentAction.add_or_delete_stage: _DRAFT,
    TournamentAction.build_stages: _DRAFT,
    TournamentAction.change_stage: _NOT_OVER,
    TournamentAction.generate_matches: _NOT_OVER,
    TournamentAction.reset_stage: _NOT_OVER,
    TournamentAction.report_result: _LIVE,
    TournamentAction.answer_result: _LIVE,
    TournamentAction.enter_result: _LIVE,
    TournamentAction.correct_result: _LIVE | {TournamentStatus.closed},
    TournamentAction.delete_result: _LIVE,
    TournamentAction.set_walkover: _LIVE,
    TournamentAction.dispute_match: _LIVE,
    TournamentAction.reschedule_match: _NOT_OVER,
    TournamentAction.set_match_host: _NOT_OVER,
    TournamentAction.post_match_chat: _NOT_OVER,
}

# Actions that decide a match: refused before the tournament runs, and
# with their own reason once it has been canceled.
_DECIDING_ACTIONS = frozenset(
    {
        TournamentAction.report_result,
        TournamentAction.answer_result,
        TournamentAction.enter_result,
        TournamentAction.correct_result,
        TournamentAction.delete_result,
        TournamentAction.set_walkover,
        TournamentAction.dispute_match,
    }
)


def is_action_allowed(
    status: TournamentStatus, action: TournamentAction
) -> bool:
    """Return `True` if the action is allowed in a tournament of that
    status."""
    return status in _ALLOWED_STATUSES[action]


def check_action(
    status: TournamentStatus, action: TournamentAction
) -> Result[None, str]:
    """Return why the action is refused in a tournament of that status,
    if it is."""
    if is_action_allowed(status, action):
        return Ok(None)

    refusal = _get_match_refusal(status, action) or _get_refusal(status, action)
    return Err(refusal)


def _get_match_refusal(
    status: TournamentStatus, action: TournamentAction
) -> str | None:
    """Return the reason an action on a match names, if it is not the
    general one."""
    if action in _DECIDING_ACTIONS:
        if status == TournamentStatus.draft:
            return gettext(
                'Results can only be reported while the tournament is running.'
            )
        if status == TournamentStatus.canceled:
            return gettext('The tournament has been canceled.')
    if status == TournamentStatus.closed:
        return _get_refusal_in_closed_tournament(action)
    return None


def _get_refusal_in_closed_tournament(action: TournamentAction) -> str | None:
    """Every match of a completed tournament is decided; name that."""
    match action:
        case TournamentAction.set_walkover | TournamentAction.set_match_host:
            return gettext(
                'The match already has a result. Correct the result to change it.'
            )
        case TournamentAction.dispute_match:
            return gettext(
                'A dispute is only possible for open matches. A completed result '
                'can be corrected.'
            )
        case TournamentAction.reschedule_match:
            return gettext('Completed matches cannot be rescheduled.')
        case _:
            return None


_REFUSALS = {
    TournamentAction.add_or_delete_stage: lazy_gettext(
        'Stages can only be changed in draft.'
    ),
    TournamentAction.build_stages: lazy_gettext(
        'The stage structure can only be built in draft.'
    ),
    TournamentAction.generate_matches: lazy_gettext(
        'Completed or canceled tournaments cannot be regenerated.'
    ),
    TournamentAction.reset_stage: lazy_gettext(
        'Completed or canceled tournaments cannot be reset.'
    ),
}
_REFUSAL_AFTER_THE_END = lazy_gettext(
    'Completed or canceled tournaments cannot be changed.'
)


def _get_refusal(status: TournamentStatus, action: TournamentAction) -> str:
    """The general reason; after the end, the stage builder names the
    end, not the draft."""
    if status in _OVER and action == TournamentAction.build_stages:
        return str(_REFUSAL_AFTER_THE_END)
    return str(_REFUSALS.get(action, _REFUSAL_AFTER_THE_END))


def lock_tournament_of_party(
    party_id: PartyID, tournament_id: TournamentID, *, shared: bool = False
) -> DbTournament | None:
    """Lock the tournament row and return it, if it belongs to the
    party."""
    db_tournament = (
        lock_tournament_shared(tournament_id)
        if shared
        else lock_tournament(tournament_id)
    )
    if db_tournament is None or db_tournament.party_id != party_id:
        return None

    return db_tournament


def lock_tournament_for(
    party_id: PartyID,
    tournament_id: TournamentID,
    action: TournamentAction,
    *,
    shared: bool = False,
) -> Result[DbTournament, str]:
    """Lock the tournament, then check that the action is allowed.

    Lock it exclusively for an action that changes the tournament's
    structure or field, shared for one that changes a single row of it
    (actions of that kind do not wait for each other).
    """
    db_tournament = lock_tournament_of_party(
        party_id, tournament_id, shared=shared
    )
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    status = TournamentStatus(db_tournament.status)
    if (check := check_action(status, action)).is_err():
        return Err(check.unwrap_err())

    return Ok(db_tournament)


def lock_match_of_tournament(
    party_id: PartyID,
    tournament_id: TournamentID,
    match_id: MatchID,
    action: TournamentAction | None = None,
) -> Result[tuple[DbTournament, DbTournamentMatch], str]:
    """Lock the tournament shared, then the match, and return both; with
    an action, check that it is allowed first.

    Actions on the same match run one after the other; actions on
    different matches do not wait for each other, but for a change of
    the tournament's structure or field. An action that may decide the
    match (reporting, confirming, correcting …) also locks the stage
    first: actions that may complete the stage run one after the other,
    so the last of them sees the stage completed and announces it.
    """
    db_tournament = lock_tournament_of_party(
        party_id, tournament_id, shared=True
    )
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    if action is not None:
        status = TournamentStatus(db_tournament.status)
        if (check := check_action(status, action)).is_err():
            return Err(check.unwrap_err())

    _lock_stage_if_deciding(match_id, action)

    db_match = lock_match(match_id)
    if db_match is None or db_match.tournament_id != tournament_id:
        return Err(gettext('Unknown match.'))

    return Ok((db_tournament, db_match))


def _lock_stage_if_deciding(
    match_id: MatchID, action: TournamentAction | None
) -> None:
    """Lock the stage of the match (before the match, see `locks`) for
    an action that may decide it (none given: a participant's report)."""
    if action is not None and action not in _DECIDING_ACTIONS:
        return

    stage_id = db.session.scalar(
        select(DbTournamentMatch.stage_id).filter_by(id=match_id)
    )
    if stage_id is not None:
        lock_stage(stage_id)
