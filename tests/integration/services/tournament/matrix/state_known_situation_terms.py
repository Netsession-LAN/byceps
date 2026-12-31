"""
The terms the known deviations of the table "tournament situation ×
action" (state tables) are written in: the error messages its error keys
(`err:…`) stand for, and which cells a rule covers.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable

from .state_known import ErrorTexts, KnownStateDeviation
from .state_world import LIVE_SITUATIONS


# Each key names the messages the code shows for exactly that reason. A
# message about a wider reason ("only in draft" for a closed tournament)
# is not the reason the table names; the cell shows "other message".
ERROR_TEXTS: ErrorTexts = {
    'cancel_first': (
        (
            'Only drafts and canceled tournaments can be deleted. Cancel the '
            'tournament first.'
        ),
    ),
    'checkin_not_ended': (
        (
            'The check-in has not started yet. Matches can only be generated '
            'after the check-in has ended.'
        ),
        (
            'The check-in is still running. Matches can only be generated '
            'after the check-in has ended.'
        ),
    ),
    'checkin_times_invalid': (
        'The check-in must end after it starts.',
        'The check-in must not end after the start of the tournament.',
    ),
    'checkin_not_possible': (
        (
            'In a draft, participants can only be checked in while the '
            'check-in is open.'
        ),
    ),
    'checkin_window_not_open': ('The check-in is not open right now.',),
    'match_completed': (
        'The match already has a result. Correct the result to change it.',
        'The match already has a result.',
        (
            'A dispute is only possible for open matches. A completed result '
            'can be corrected.'
        ),
        'Completed matches cannot be rescheduled.',
        'No result can be reported in this match state.',
    ),
    'main_stage_too_small': (
        (
            'The participant limit (%(limit)s) is larger than the main stage '
            '(%(size)s). Plan a preliminary round or choose a larger main '
            'stage.'
        ),
    ),
    'matches_generated': (
        'The check-in is over: the matches have been drawn.',
    ),
    'mode_only_in_draft': (
        'The tournament mode can only be changed in draft.',
    ),
    'no_stage': ('At least one stage is required.',),
    'not_draft': (
        'Only a tournament that has not started yet can be started.',
    ),
    'not_draft_or_live': (
        'Completed tournaments cannot be canceled.',
        'The tournament has already been canceled.',
    ),
    'not_live': (
        'Only the start of a running tournament can be undone.',
        'Canceled tournaments cannot be completed.',
        'The tournament has already been completed.',
        'Only running tournaments can be completed.',
    ),
    'nothing_played': (
        'Nothing has been played yet. Cancel the tournament instead.',
    ),
    'only_in_draft': ('Participants can only be managed in draft.',),
    'open_matches': (
        (
            '%(count)s matches are still open. Please enter all results '
            'first (or score the matches as walkovers).'
        ),
    ),
    'registration_closed': (
        'The registration is closed.',
        'The tournament has been started. Registration is closed.',
        'The publication has been withdrawn. Registration is closed.',
        'Registration is closed.',
        'Registration is only possible before the tournament starts.',
    ),
    'registration_deadline_passed': ('The registration deadline has passed.',),
    'registration_mode_only_in_draft': (
        'The registration mode can only be changed in draft.',
    ),
    'results_reported': (
        'Once results have been reported, the start can no longer be undone.',
    ),
    'roster_locked': ('The team rosters are locked. Please contact an admin.',),
    'slot_is_fed': (
        (
            'This slot depends on a previous match and cannot be changed '
            'manually.'
        ),
    ),
    'slots_only_in_draft': ('Matches can only be assigned in draft.',),
    'stage_generated': (
        (
            'The matches of this stage have already been generated. Reset '
            'the stage to change it.'
        ),
    ),
    'stage_has_results': (
        (
            'This stage already has reported results. Regenerating would '
            'delete them; delete the results first if necessary.'
        ),
        (
            'This stage already has reported results. Reset the stage to '
            'change it.'
        ),
    ),
    'stages_only_in_draft': ('Stages can only be changed in draft.',),
    'structure_has_drawn_stages': (
        (
            'Participants have already been drawn. Reset the stages to '
            'replace the structure.'
        ),
    ),
    'structure_needs_no_stages': ('The tournament already has stages.',),
    'structure_only_in_draft': (
        'The stage structure can only be built in draft.',
        'The structure can only be replaced in draft.',
    ),
    'not_a_follow_up_stage': ('This stage does not take the best of others.',),
    'publication_only_before_start': (
        'The publication can only be changed before the tournament starts.',
    ),
    'group_stage_without_follow_up': (
        (
            'The group stage "%(name)s" needs a following stage that takes '
            'the best of its groups.'
        ),
    ),
    'team_fixed_after_start': (
        'While the tournament is running, only the team logo can be changed.',
        'Teams can only be managed in draft.',
    ),
    'team_in_bracket': (
        (
            'The team is already in the bracket and can no longer be set to '
            '"not ready". Please contact an admin.'
        ),
    ),
    'team_size_invalid': ('The team is incomplete. ',),
    'too_few_ready': ('At least two ready participants are required.',),
    'tournament_canceled': ('The tournament has been canceled.',),
    'tournament_not_live': (
        'Results can only be reported while the tournament is running.',
    ),
    'tournament_over': (
        'Completed or canceled tournaments cannot be regenerated.',
        'Completed or canceled tournaments cannot be reset.',
        'Completed or canceled tournaments cannot be changed.',
    ),
    'tournament_started': (
        'Withdrawing is no longer possible because the tournament is closed.',
        (
            'Withdrawing is no longer possible because the tournament has '
            'been canceled.'
        ),
        (
            'Withdrawing is no longer possible because the tournament has '
            'already started.'
        ),
    ),
}


# --- which cells --------------------------------------------------------------

ALL = None
END = frozenset({'canceled', 'closed'})
DRAFT = frozenset(
    {
        'draft_reg_closed',
        'draft_reg_open',
        'draft_reg_deadline_passed',
        'draft_checkin_open',
    }
)
NOT_DRAFT = LIVE_SITUATIONS | END
UNDRAWN = frozenset(
    {
        'live_before_checkin',
        'live_checkin_open',
        'live_checkin_closed_not_drawn',
    }
)
CANCELED = frozenset({'canceled'})
ALLOWED = 'allowed'
FORBIDDEN = 'forbidden'
OTHER_MESSAGE = 'forbidden (other message:'
NO_MESSAGE = 'forbidden (no message for the error key)'
ROSTER_ACTIONS = (
    'site.regenerate_team_invite_code',
    'site.assign_team_captain',
    'site.remove_team_member',
    'site.add_team_member',
)


def cells(
    actions: str | tuple[str, ...],
    states: frozenset | None,
    variant: str = '',
) -> Callable[[dict], bool]:
    """The cells of the actions (and the variant, by its start) in the
    situations given (`ALL`: in every one)."""
    names = (actions,) if isinstance(actions, str) else actions

    def applies(row: dict) -> bool:
        return (
            row['action'] in names
            and (states is None or row['state'] in states)
            and row['variant'].startswith(variant)
        )

    return applies


def any_of(*predicates: Callable[[dict], bool]) -> Callable[[dict], bool]:
    return lambda row: any(predicate(row) for predicate in predicates)


def rule(finding: str, summary: str, applies, actual: str):
    return KnownStateDeviation(
        finding=finding,
        summary=f'{finding}: {summary}',
        applies=applies,
        actual=actual,
    )
