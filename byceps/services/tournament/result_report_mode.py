"""
byceps.services.tournament.result_report_mode
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Who may report a match result in a stage, and the match state afterwards
(stage setting `result_report_mode`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask_babel import gettext

from .models import MatchState, Stage, TournamentMode


RESULT_REPORT_MODE_BOTH_MUST_CONFIRM = 'both_must_confirm'
RESULT_REPORT_MODE_WINNER_CAN_REPORT = 'winner_can_report'
RESULT_REPORT_MODE_LOSER_CAN_REPORT = 'loser_can_report'
RESULT_REPORT_MODE_ADMIN_ONLY = 'admin_only'
RESULT_REPORT_MODES = {
    RESULT_REPORT_MODE_BOTH_MUST_CONFIRM,
    RESULT_REPORT_MODE_WINNER_CAN_REPORT,
    RESULT_REPORT_MODE_LOSER_CAN_REPORT,
    RESULT_REPORT_MODE_ADMIN_ONLY,
}


def is_stage_result_reporting_admin_only(stage: Stage | None) -> bool:
    """Return `True` if only admins/referees may enter results in the stage."""
    if stage is None:
        return False
    return (
        get_stage_result_report_mode(stage.settings)
        == RESULT_REPORT_MODE_ADMIN_ONLY
    )


def get_stage_result_report_mode(stage_settings: dict[str, Any] | None) -> str:
    if not stage_settings:
        return RESULT_REPORT_MODE_BOTH_MUST_CONFIRM

    raw_value = stage_settings.get('result_report_mode')
    if raw_value in RESULT_REPORT_MODES:
        return raw_value

    return RESULT_REPORT_MODE_BOTH_MUST_CONFIRM


def validate_actor_matches_report_mode(
    tournament_mode: TournamentMode,
    stage_result_report_mode: str,
    *,
    actor_is_admin_or_referee: bool,
    actor_slot_no: int | None,
    winner_slot: int | None,
) -> str | None:
    if actor_is_admin_or_referee:
        return None

    if stage_result_report_mode == RESULT_REPORT_MODE_ADMIN_ONLY:
        return gettext('In this stage, only admins enter results.')

    if tournament_mode != TournamentMode.duel:
        return None

    return _validate_duel_reporter(
        stage_result_report_mode,
        actor_slot_no=actor_slot_no,
        winner_slot=winner_slot,
    )


def _validate_duel_reporter(
    stage_result_report_mode: str,
    *,
    actor_slot_no: int | None,
    winner_slot: int | None,
) -> str | None:
    if stage_result_report_mode == RESULT_REPORT_MODE_BOTH_MUST_CONFIRM:
        return None

    if winner_slot is None:
        return gettext('A winner must be provided.')
    if actor_slot_no is None:
        return gettext('Only participants of this match can report a result.')

    return _validate_duel_reporter_side(
        stage_result_report_mode, actor_slot_no, winner_slot
    )


def _validate_duel_reporter_side(
    stage_result_report_mode: str, actor_slot_no: int, winner_slot: int
) -> str | None:
    if stage_result_report_mode == RESULT_REPORT_MODE_WINNER_CAN_REPORT:
        if actor_slot_no != winner_slot:
            return gettext(
                'Only the winner can report the result for this stage.'
            )
        return None

    if stage_result_report_mode == RESULT_REPORT_MODE_LOSER_CAN_REPORT:
        if actor_slot_no == winner_slot:
            return gettext(
                'Only the loser can report the result for this stage.'
            )
        return None

    return None


def determine_post_report_state(
    tournament_mode: TournamentMode,
    stage_result_report_mode: str,
    *,
    actor_is_admin_or_referee: bool,
    reports_agree: bool,
    conflicting_duel_reports: bool,
) -> MatchState:
    if actor_is_admin_or_referee:
        return MatchState.completed

    if tournament_mode == TournamentMode.ffa:
        return MatchState.needs_admin_review

    if stage_result_report_mode in {
        RESULT_REPORT_MODE_WINNER_CAN_REPORT,
        RESULT_REPORT_MODE_LOSER_CAN_REPORT,
    }:
        return MatchState.completed

    return _determine_post_duel_report_state(
        reports_agree, conflicting_duel_reports
    )


def _determine_post_duel_report_state(
    reports_agree: bool, conflicting_duel_reports: bool
) -> MatchState:
    """Return the state of a duel match after a report of one side that
    has to be confirmed by the other side."""
    if conflicting_duel_reports:
        return MatchState.needs_admin_review

    if reports_agree:
        return MatchState.completed

    return MatchState.pending_confirmation
