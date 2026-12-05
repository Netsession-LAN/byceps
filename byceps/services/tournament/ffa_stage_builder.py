"""
byceps.services.tournament.ffa_stage_builder
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Stage builder for FFA tournaments: settings.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any


from .ffa_stage_builder_stage_preview import (
    preview_ffa_stage_builder_stage as preview_ffa_stage_builder_stage,
)
from .ffa_stage_builder_validation import (
    validate_ffa_stage_builder_settings as validate_ffa_stage_builder_settings,
)
from .models import (
    TournamentMode,
)
from .result_report_mode import (
    RESULT_REPORT_MODE_ADMIN_ONLY,
)
from .stage_builder_settings import (
    STAGE_BUILDER_GENERATION_BASIS,
    STAGE_BUILDER_KIND_V1,
)
from .stage_builder_timing import StageTiming


def build_ffa_stage_builder_common_settings(
    *,
    main_stage_size: int,
    max_players_per_match: int,
    timing: StageTiming,
) -> dict[str, Any]:
    settings: dict[str, Any] = {
        'builder_kind': STAGE_BUILDER_KIND_V1,
        'builder_generation_basis': STAGE_BUILDER_GENERATION_BASIS,
        'builder_mode': TournamentMode.ffa.value,
        'builder_main_stage_size': main_stage_size,
        'max_players_per_match': max_players_per_match,
        'result_report_mode': RESULT_REPORT_MODE_ADMIN_ONLY,
    }
    settings.update(timing.settings())
    return settings
