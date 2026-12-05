"""
byceps.services.tournament.stage_grand_final
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The grand final option of double elimination stages.

The option is kept in the stage settings (key `grand_final`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from .models import GrandFinal, StageType


GRAND_FINAL_SETTING_KEY = 'grand_final'

# Whether a single elimination stage has a match for 3rd place (from 4
# participants on); unset means yes.
CONSOLATION_FINAL_SETTING_KEY = 'include_consolation_final'


def get_grand_final(settings: dict[str, Any] | None) -> GrandFinal:
    """Return the grand final option; a single grand final if unset."""
    raw_value = (settings or {}).get(GRAND_FINAL_SETTING_KEY)
    try:
        return GrandFinal(raw_value)
    except ValueError:
        return GrandFinal.single


def has_double_grand_final(stage: Any) -> bool:
    """Tell if the stage is a double elimination stage with a double
    grand final."""
    if stage is None or stage.type != StageType.double_elimination:
        return False

    return get_grand_final(stage.settings) == GrandFinal.double
