"""
byceps.services.tournament.stage_builder_timing
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Timing of the stages created by the stage builder.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass

from flask_babel import gettext


@dataclass(frozen=True, kw_only=True)
class StageTiming:
    match_duration_minutes: int | None
    max_matches_per_round: int | None
    break_between_rounds_minutes: int | None

    def validate(self) -> str | None:
        if self.match_duration_minutes is not None and not (
            1 <= self.match_duration_minutes <= 240
        ):
            return gettext('Invalid match duration.')
        if self.max_matches_per_round is not None and not (
            1 <= self.max_matches_per_round <= 256
        ):
            return gettext('Invalid maximum number of matches per round.')
        if self.break_between_rounds_minutes is not None and not (
            0 <= self.break_between_rounds_minutes <= 240
        ):
            return gettext('Invalid break between rounds.')
        return None

    def settings(self) -> dict[str, int]:
        """Only the values that were given."""
        values = {
            'match_duration_minutes': self.match_duration_minutes,
            'max_matches_per_round': self.max_matches_per_round,
            'break_between_rounds_minutes': self.break_between_rounds_minutes,
        }
        return {
            key: value for key, value in values.items() if value is not None
        }
