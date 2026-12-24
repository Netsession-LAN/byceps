"""
byceps.services.tournament.qualifier_finals.extension
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Hooks the main round from several qualifier stages into the tournament
core: a stage filled with qualifiers can be drawn automatically once
its source stages are completed, seeded by rank, with byes for missing
places, and with a start of its own. Added by hand, a single or double
elimination stage may take its qualifiers from single elimination
stages.

Everything is registered once, when this module is imported. As long
as no stage has one of the settings (see `settings`), everything works
as without this extension.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import Blueprint

from byceps.services.tournament.models import StageFamily, StageType
from byceps.services.tournament.participant_sources import (
    register_stage_selector_resolver,
)
from byceps.services.tournament.stage_pairs import (
    register_stage_pair,
    StagePair,
)
from byceps.services.tournament.stage_settings_merge import (
    register_form_setting_keys,
)
from byceps.services.tournament.stage_start_times import (
    register_stage_start_resolver,
)

from . import auto_generation  # noqa: F401 - connects to the signal
from .selection import find_stage_selector
from .settings import SETTING_KEYS
from .start_times import find_stage_start


def register_admin(blueprint: Blueprint) -> None:
    from .blueprints.admin.registration import register_admin_parts

    register_admin_parts(blueprint)


# A main round may take its qualifiers from several knockout stages
# (added by hand; no template creates such a structure).
QUALIFIER_STAGE_TYPE = StageType.single_elimination
MAIN_STAGE_TYPES = [
    StageType.single_elimination,
    StageType.double_elimination,
]


def _register() -> None:
    for main_type in MAIN_STAGE_TYPES:
        register_stage_pair(
            StagePair(
                family=StageFamily.duel,
                preliminary_type=QUALIFIER_STAGE_TYPE,
                main_type=main_type,
                by_hand_only=True,
            )
        )
    # The stage form edits them: an unchecked field clears its setting.
    register_form_setting_keys(set(SETTING_KEYS))
    register_stage_selector_resolver(find_stage_selector)
    register_stage_start_resolver(find_stage_start)


_register()
