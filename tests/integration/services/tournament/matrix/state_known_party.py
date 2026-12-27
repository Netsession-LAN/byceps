"""
Known deviations of the code from the state table "party × action",
by finding, and the messages the error keys of the table stand for.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .state_known import ErrorTexts, KnownStateDeviation


ERROR_TEXTS: ErrorTexts = {
    'checkin_times_invalid': (
        'The check-in must end after it starts.',
        'The check-in must not end after the start of the tournament.',
    ),
    'unknown_user': ('The specified user was not found.',),
    'logo_in_use': (
        (
            'The logo is used by %(count)s sponsored tournament(s) and '
            'cannot be deleted.'
        ),
        'The logo is used by %(count)s tournament(s) and cannot be deleted.',
    ),
    'slug_taken': ('This slug is already in use.',),
    'no_tournament_chosen': ('Please choose a tournament to copy.',),
}


KNOWN_PARTY_DEVIATIONS: list[KnownStateDeviation] = []
