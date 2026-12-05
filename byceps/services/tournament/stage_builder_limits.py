"""
byceps.services.tournament.stage_builder_limits
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A plan of the stage builder must take every participant the tournament
admits: without a preliminary round, the participant limit must fit
into the main stage.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from .models import StageBuilderStructure


def get_participant_limit_error(
    participant_limit: int | None, structure: StageBuilderStructure
) -> str | None:
    """Return an error message, or `None` if the plan fits the limit."""
    if structure.preliminary_type is not None or participant_limit is None:
        return None

    if participant_limit <= structure.main_stage_size:
        return None

    return gettext(
        'The participant limit (%(limit)s) is larger than the main stage '
        '(%(size)s). Plan a preliminary round or choose a larger main '
        'stage.',
        limit=participant_limit,
        size=structure.main_stage_size,
    )
