"""
byceps.services.tournament.ffa_stage_builder_validation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Validation of the FFA stage builder settings.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from byceps.util.result import Err, Ok, Result

from .models import (
    StageType,
)
from .models import StageBuilderStructure
from .stage_builder_settings import (
    STAGE_BUILDER_MAIN_STAGE_SIZES,
)


def validate_ffa_stage_builder_settings(
    options: StageBuilderStructure,
) -> Result[None, str]:
    error = _check_ffa_stage_builder_structure(
        main_stage_type=options.main_stage_type,
        main_stage_size=options.main_stage_size,
        preliminary_type=options.preliminary_type,
        generation_basis=options.generation_basis,
    )
    if error is not None:
        return Err(error)

    error = _check_ffa_stage_builder_max_players(
        main_stage_type=options.main_stage_type,
        preliminary_type=options.preliminary_type,
        max_players_per_match=options.max_players_per_match,
    )
    if error is not None:
        return Err(error)

    return Ok(None)


_ALLOWED_FFA_STAGE_BUILDER_STAGE_TYPES = {
    StageType.ffa_single_elimination,
    StageType.ffa_flatout2_single_elimination,
}


def _check_ffa_stage_builder_structure(
    *,
    main_stage_type: StageType,
    main_stage_size: int,
    preliminary_type: StageType | None,
    generation_basis: str,
) -> str | None:
    allowed_ffa_stage_types = _ALLOWED_FFA_STAGE_BUILDER_STAGE_TYPES
    if main_stage_type not in allowed_ffa_stage_types:
        return gettext(
            'This main stage type is not supported by the FFA stage builder.'
        )

    if main_stage_size not in STAGE_BUILDER_MAIN_STAGE_SIZES:
        return gettext('Invalid main stage size.')

    if generation_basis != 'ready':
        return gettext('Invalid generation basis.')

    if (
        preliminary_type is not None
        and preliminary_type not in allowed_ffa_stage_types
    ):
        return gettext(
            'This preliminary round type is not supported by the FFA stage '
            'builder.'
        )

    return None


def _check_ffa_stage_builder_max_players(
    *,
    main_stage_type: StageType,
    preliminary_type: StageType | None,
    max_players_per_match: int | None,
) -> str | None:
    if max_players_per_match is None:
        return gettext(
            'Please specify the maximum number of players per match for the '
            'FFA stage builder.'
        )

    if max_players_per_match < 2 or max_players_per_match > 64:
        return gettext('Invalid maximum number of players per match.')

    if _has_invalid_flatout2_heat_size(main_stage_type, max_players_per_match):
        return gettext('FlatOut 2 requires 6 to 8 players per match.')

    if _has_invalid_flatout2_heat_size(preliminary_type, max_players_per_match):
        return gettext('FlatOut 2 requires 6 to 8 players per match.')

    return None


def _has_invalid_flatout2_heat_size(
    stage_type: StageType | None, max_players_per_match: int
) -> bool:
    return stage_type == StageType.ffa_flatout2_single_elimination and (
        max_players_per_match < 6 or max_players_per_match > 8
    )
