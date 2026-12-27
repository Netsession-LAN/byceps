"""
Known deviations of the code from the stage level of the state tables
(`state_stage_action`), by finding, and the messages the error keys
of that table stand for. No deviation is known at the moment.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .state_known import ErrorTexts, KnownStateDeviation


ERROR_TEXTS: ErrorTexts = {
    'nothing_to_reset': ('This stage has no matches that could be reset.',),
    'stages_only_in_draft': ('Stages can only be changed in draft.',),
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
    'too_few_participants': ('Too few participants for the seed assignment.',),
    'stage_generated': (
        (
            'The matches of this stage have already been generated. Reset '
            'the stage to change it.'
        ),
    ),
    'duplicate_qualifiers': (
        (
            'These participants qualified more than once: %(names)s. Change '
            'the source stages so that everyone qualifies only once.'
        ),
    ),
    'source_not_completed': ('Stage "%(stage_name)s" is not completed yet.',),
    'team_size_invalid': (
        'These teams do not have the required size: %(names)s. ',
    ),
    'too_few_qualifiers': (
        (
            'Source stage "%(name)s" has only %(count)s ranked participants, '
            'but the top %(top_n)s are required.'
        ),
    ),
    'groups_too_small': (
        (
            'No suitable preliminary round distribution could be found for '
            'Round Robin Groups. Choose a different main stage size or a '
            'different preliminary round format.'
        ),
    ),
    'follow_up_stage_generated': (
        (
            'A following stage was already generated from this stage. Reset '
            'that stage first.'
        ),
    ),
    'tournament_over': ('Completed or canceled tournaments cannot be reset.',),
}


KNOWN_DEVIATIONS: list[KnownStateDeviation] = []
