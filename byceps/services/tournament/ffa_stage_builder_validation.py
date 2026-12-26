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
    StageFamily,
    StageType,
)
from .models import StageBuilderStructure
from .stage_pairs import get_main_stage_types, is_stage_pair_allowed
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


def _check_ffa_stage_builder_structure(
    *,
    main_stage_type: StageType,
    main_stage_size: int,
    preliminary_type: StageType | None,
) -> str | None:
    if main_stage_type not in get_main_stage_types(StageFamily.ffa):
        return gettext(
            'This main stage type is not supported by the FFA stage builder.'
        )

    if main_stage_size not in STAGE_BUILDER_MAIN_STAGE_SIZES:
        return gettext('Invalid main stage size.')

    if _combines_flatout2(preliminary_type, main_stage_type):
        return gettext(
            'FlatOut 2 cannot be combined with another type of stage in '
            'the stage builder.'
        )

    if not is_stage_pair_allowed(
        StageFamily.ffa, preliminary_type, main_stage_type
    ):
        return gettext(
            'This preliminary round type is not supported by the FFA stage '
            'builder.'
        )

    return None


def _combines_flatout2(
    preliminary_type: StageType | None, main_stage_type: StageType
) -> bool:
    """FlatOut 2 needs a host per match, which the automatic generation
    of a main stage after another type of preliminary round cannot
    choose. FlatOut 2 throughout has its own builder."""
    if preliminary_type is None:
        return False

    flatout2 = StageType.ffa_flatout2_single_elimination
    return (preliminary_type == flatout2) != (main_stage_type == flatout2)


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
