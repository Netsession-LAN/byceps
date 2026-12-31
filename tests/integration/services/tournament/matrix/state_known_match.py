"""
State tables, match level: the messages the error keys of the target table
stand for, and the known deviations of the code (by finding).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.tournament.models import StageType

from . import state_world_match
from .state_known import ErrorTexts, KnownStateDeviation


# Assigned by meaning (the code was read for it). Keys without a text
# that names their reason are left out on purpose (see the findings).
ERROR_TEXTS: ErrorTexts = {
    'match_not_ready': (
        'Not all participants of this match have been determined yet.',
        'Both participants must be set before a result can be reported.',
        (
            'An FFA match needs at least two occupied slots before a result '
            'can be saved.'
        ),
        (
            'A FlatOut 2 match needs at least two occupied slots before a '
            'result can be saved.'
        ),
        (
            'The opponent has not been determined yet: an earlier match is '
            'still open.'
        ),
    ),
    'match_completed': (
        'The match already has a result. Correct the result to change it.',
        'The match already has a result.',
        'Completed matches cannot be rescheduled.',
        (
            'A dispute is only possible for open matches. A completed result '
            'can be corrected.'
        ),
    ),
    'no_result': ('No result is saved for this match.',),
    'swiss_results_cannot_be_deleted': (
        'Saved results cannot be deleted in Swiss stages yet.',
    ),
    'successor_has_result': (
        (
            'The result cannot be deleted because a follow-up match already '
            'has a reported result.'
        ),
        (
            'The result cannot be deleted because a follow-up match (round '
            '%(round_no)s, match %(match_no)s) already has a reported result.'
        ),
        (
            'The winner can no longer be changed because a follow-up match '
            'already has a result. Delete that result first.'
        ),
        (
            'The winner can no longer be changed because a follow-up match '
            '(round %(round_no)s, match %(match_no)s) already has a result. '
            'Delete that result first.'
        ),
        'A following match already has a result.',
    ),
    'admin_decides': ('The tournament admins decide this match.',),
    'already_disputed': (
        'The match is already disputed.',
        'Match is awaiting admin review.',
    ),
    'nothing_to_contest': (
        'No reported result waits for your confirmation.',
        'Only a completed result can be contested.',
        'The tournament admins have decided this result.',
        'Your side has reported or confirmed this result.',
        'A later round already has a result.',
    ),
    'slots_only_in_draft': ('Matches can only be assigned in draft.',),
    'not_flatout2': ('This match does not belong to a FlatOut 2 stage.',),
    'admins_enter_results': (
        'In this stage, only admins enter results.',
        'FFA results are entered in the admin area only.',
    ),
    'later_round_played': (
        (
            'The winner can no longer be changed because a follow-up match '
            'already has a result. Delete that result first.'
        ),
        (
            'The winner can no longer be changed because a follow-up match '
            '(round %(round_no)s, match %(match_no)s) already has a result. '
            'Delete that result first.'
        ),
        (
            'The winner can no longer be changed because round %(round_no)s '
            'has already been played.'
        ),
    ),
    'host_not_in_match': ('The selected host does not play in this match.',),
    'walkover_not_for_ffa': (
        'Walkovers are not available in free-for-all matches.',
    ),
    'other_side_reports': (
        'Only the winner can report the result for this stage.',
        'Only the loser can report the result for this stage.',
    ),
}


def _cell(action: str, states=None, modes=None, families=None, types=None):
    """Cells of the action (not the unreachable ones) in the match
    states, report modes and families given (`None`: all); `types`: only
    while the family is played with one of these stage types (crossing,
    T3, plays a family with each of its types)."""

    def applies(row: dict) -> bool:
        state, mode, family = row['state'].split('|')
        return (
            row['action'] == action
            and row['expected'] != 'unreachable'
            and (states is None or state in states)
            and (modes is None or mode in modes)
            and (families is None or family in families)
            and (types is None or _played_type(family) in types)
        )

    return applies


def _played_type(family: str):
    return state_world_match.FAMILY_STAGE_TYPES[family]


def _participant_chat_waiting_double_elimination(row: dict) -> bool:
    return row['variant'] == 'participant of the match' and _cell(
        'site.post_match_chat',
        {'pending'},
        families={'ko'},
        types={StageType.double_elimination},
    )(row)


# New deviations go here, by finding.
RULES: list[KnownStateDeviation] = [
    KnownStateDeviation(
        finding='chat-waiting-double-elimination',
        summary='in double elimination, a participant of a match that '
        'still waits for its opponent cannot write in the match chat '
        '(single elimination allows it; crossing, T3)',
        applies=_participant_chat_waiting_double_elimination,
        actual='forbidden',
    ),
]
