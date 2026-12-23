"""
byceps.services.tournament.knockout_preliminary.template
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The template "Knockout preliminary round + knockout": a single
elimination preliminary round before a single or double elimination
main stage, played out (with or without a match for third place) or
stopped as soon as as many are left as advance.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from flask_babel import gettext, lazy_gettext
from wtforms import SelectField
from wtforms.validators import Optional

from byceps.services.tournament.forms.stage_template import (
    grand_final_field,
    main_stage_size_field,
    main_stage_type_field,
)
from byceps.services.tournament.models import Stage, StageType, TournamentMode
from byceps.services.tournament.stage_grand_final import (
    CONSOLATION_FINAL_SETTING_KEY,
)
from byceps.services.tournament.stage_template_apply import (
    build_with_stage_builder,
    default_size_values,
    get_default_main_stage_size,
    get_grand_final,
    get_main_stage_type,
)
from byceps.services.tournament.stage_template_models import (
    StageTemplate,
    StageTemplateRequest,
)
from byceps.util.result import Result

from .settings import PLAY_UNTIL_REMAINING_KEY


TEMPLATE_KEY = 'knockout_preliminary_and_knockout'
OPTION_NAME = 'knockout_preliminary_mode'

PLAY_OUT_WITH_THIRD_PLACE = 'play_out_third_place'
PLAY_OUT = 'play_out'
STOP = 'stop'


def make_mode_field() -> SelectField:
    return SelectField(
        lazy_gettext('Single elimination preliminary round'),
        validators=[Optional()],
        choices=[
            (
                PLAY_OUT_WITH_THIRD_PLACE,
                lazy_gettext('Play out, with a match for 3rd place'),
            ),
            (PLAY_OUT, lazy_gettext('Play out, without a match for 3rd place')),
            (STOP, lazy_gettext('Stop when as many are left as advance')),
        ],
        default=PLAY_OUT_WITH_THIRD_PLACE,
    )


def to_settings(value: Any, main_stage_size: int) -> dict[str, Any]:
    """Return the settings of the preliminary stage for the choice."""
    if value == STOP:
        return {
            PLAY_UNTIL_REMAINING_KEY: main_stage_size,
            CONSOLATION_FINAL_SETTING_KEY: False,
        }

    return {
        PLAY_UNTIL_REMAINING_KEY: None,
        CONSOLATION_FINAL_SETTING_KEY: value != PLAY_OUT,
    }


def _make_fields() -> dict[str, Any]:
    return {
        'main_stage_size': main_stage_size_field(),
        'main_stage_type': main_stage_type_field(),
        'grand_final': grand_final_field(),
        OPTION_NAME: make_mode_field(),
    }


def _default_values(participant_limit: int | None) -> dict[str, Any]:
    return default_size_values(participant_limit) | {
        OPTION_NAME: PLAY_OUT_WITH_THIRD_PLACE
    }


def _get_main_stage_size(request: StageTemplateRequest) -> int:
    value = request.values.get('main_stage_size')
    if value:
        return int(value)

    return get_default_main_stage_size(request.participant_limit)


def _get_mode(values: Mapping[str, Any]) -> str:
    return values.get(OPTION_NAME) or PLAY_OUT_WITH_THIRD_PLACE


def apply(request: StageTemplateRequest) -> Result[list[Stage], str]:
    return build_with_stage_builder(
        request,
        main_stage_type=get_main_stage_type(request.values),
        grand_final=get_grand_final(request.values),
        preliminary_type=StageType.single_elimination,
        preliminary_settings=to_settings(
            _get_mode(request.values), _get_main_stage_size(request)
        ),
    )


KNOCKOUT_PRELIMINARY_TEMPLATE = StageTemplate(
    key=TEMPLATE_KEY,
    mode=TournamentMode.duel,
    label=lambda: gettext('Knockout preliminary round + knockout'),
    description=lambda: gettext(
        'A knockout preliminary round first, played out or stopped early; '
        'the best advance to the main stage.'
    ),
    make_fields=_make_fields,
    apply=apply,
    default_values=_default_values,
)
