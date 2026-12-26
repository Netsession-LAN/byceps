"""
byceps.services.tournament.knockout_preliminary.planner_option
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The choice on the step "Preliminary round" of the stage builder: play
the knockout preliminary round out (with or without a match for third
place), or stop it as soon as as many are left as advance.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from flask_babel import gettext, lazy_gettext
from wtforms import SelectField
from wtforms.validators import Optional

from byceps.services.tournament.models import StageType
from byceps.services.tournament.stage_builder_options import (
    PreliminaryOption,
)
from byceps.services.tournament.stage_grand_final import (
    CONSOLATION_FINAL_SETTING_KEY,
)

from .bracket_cut import count_played_matches
from .settings import PLAY_UNTIL_REMAINING_KEY


OPTION_NAME = 'knockout_preliminary_mode'

PLAY_OUT_WITH_THIRD_PLACE = 'play_out_third_place'
PLAY_OUT = 'play_out'
STOP = 'stop'


def _make_field() -> Any:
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
    )


def to_settings(value: Any, main_stage_size: int) -> dict[str, Any]:
    if value == STOP:
        return {
            PLAY_UNTIL_REMAINING_KEY: main_stage_size,
            CONSOLATION_FINAL_SETTING_KEY: False,
        }

    return {
        PLAY_UNTIL_REMAINING_KEY: None,
        CONSOLATION_FINAL_SETTING_KEY: value != PLAY_OUT,
    }


def describe(value: Any, preview: Mapping[str, Any]) -> str | None:
    if not preview.get('needs_preliminary'):
        return None

    participant_count = preview['participant_count']
    main_stage_size = preview['main_stage_size']
    match_count = count_played_matches(
        participant_count,
        main_stage_size if value == STOP else None,
        with_third_place=value == PLAY_OUT_WITH_THIRD_PLACE,
    )
    if value == STOP:
        return gettext(
            'Single elimination preliminary round: %(match_count)s matches, '
            'it stops when %(size)s are left; they advance.',
            match_count=match_count,
            size=main_stage_size,
        )

    return gettext(
        'Single elimination preliminary round: %(match_count)s matches, '
        'played out; the best %(size)s by the round they reached advance.',
        match_count=match_count,
        size=main_stage_size,
    )


KNOCKOUT_PRELIMINARY_OPTION = PreliminaryOption(
    preliminary_type=StageType.single_elimination,
    name=OPTION_NAME,
    make_field=_make_field,
    description=lazy_gettext(
        'Played out, the round gives places for the seeding of the main '
        'stage. Stopped early, it needs fewer matches; all who are left '
        'are ranked equally and seeded by their seed.'
    ),
    default=PLAY_OUT_WITH_THIRD_PLACE,
    to_settings=to_settings,
    describe=describe,
)
