"""
byceps.services.tournament.best_of.extension
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Hooks best-of series into the tournament core: the stage form gets the
fields for the number of games, a match of a series shows it as a tag
and offers it to the API, and its result must fit it.

Everything is registered once, when this module is imported. As long
as no stage has one of the settings (see `settings`), everything works
as without this extension.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import Blueprint

from byceps.services.tournament.match_tags import (
    register_match_display_settings_provider,
    register_match_tag_provider,
)
from byceps.services.tournament.result_checks import register_result_check
from byceps.services.tournament.stage_settings_merge import (
    register_form_setting_keys,
)

from .checks import check_result
from .settings import SETTING_KEYS
from .tags import get_display_settings, get_tags


def register_admin(blueprint: Blueprint) -> None:
    from .blueprints.admin.registration import register_admin_parts

    register_admin_parts(blueprint)


def _register() -> None:
    register_form_setting_keys(set(SETTING_KEYS))
    register_result_check(check_result)
    register_match_tag_provider(get_tags)
    register_match_display_settings_provider(get_display_settings)


_register()
