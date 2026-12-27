"""
Known deviations of the code from the participant level of the state tables
(`state_participant_action`), by finding, and the messages the error
keys of that table stand for.

Keys without a message: `already_checked_in` and `not_checked_in`
(the check-in refuses neither).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .state_known import ErrorTexts, KnownStateDeviation


ERROR_TEXTS: ErrorTexts = {
    # The table counts "unknown" or "not found" as this reason, too.
    'participant_left': (
        'You are not registered for this tournament.',
        'This team cannot be joined.',
        'Unknown participant.',
        'Unknown team.',
        'Team not found, or you are not allowed to manage it.',
        'The participant has already been withdrawn.',
    ),
    'participant_locked': (
        (
            'This participant has been locked by an admin. Please contact an '
            'admin.'
        ),
    ),
    'matches_generated': (
        'The check-in is over: the matches have been drawn.',
    ),
    'team_not_ready': ('The team is not ready yet and cannot check in.',),
}

# No deviation is known. New deviations go here, by finding.
KNOWN_DEVIATIONS: list[KnownStateDeviation] = []
