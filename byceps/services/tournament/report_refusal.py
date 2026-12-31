"""
byceps.services.tournament.report_refusal
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Why a participant cannot report a result for a match, in a fixed
order: the tournament's situation, the stage (results entered by the
admins), then the match's state. Which side may report is checked
after that, with the report (see `result_report_mode`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from .models import MatchState, Stage, Tournament, TournamentMode
from .result_report_mode import is_stage_result_reporting_admin_only
from .tournament_situation import check_action, TournamentAction


def get_report_refusal(
    tournament: Tournament, stage: Stage | None, state: MatchState
) -> str | None:
    """Return why a participant cannot report a result, or `None`."""
    situation = check_action(tournament.status, TournamentAction.report_result)
    if situation.is_err():
        return situation.unwrap_err()

    if admins_enter_results(tournament, stage):
        return gettext('In this stage, only admins enter results.')

    return get_state_refusal(state)


def admins_enter_results(tournament: Tournament, stage: Stage | None) -> bool:
    """Tell whether only the admins enter the results (free-for-all,
    FlatOut 2, or a stage set to that)."""
    return (
        tournament.mode == TournamentMode.ffa
        or is_stage_result_reporting_admin_only(stage)
    )


def get_state_refusal(state: MatchState) -> str | None:
    """Return why no result can be reported in the match's state."""
    match state:
        case MatchState.ready | MatchState.pending_confirmation:
            return None
        case MatchState.pending:
            return gettext(
                'Not all participants of this match have been determined yet.'
            )
        case MatchState.needs_admin_review | MatchState.disputed:
            return gettext('The tournament admins decide this match.')
        case MatchState.completed:
            return gettext('The match already has a result.')
        case _:
            return gettext('No result can be reported in this match state.')
