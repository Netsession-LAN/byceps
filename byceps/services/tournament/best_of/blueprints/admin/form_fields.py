"""
byceps.services.tournament.best_of.blueprints.admin.form_fields
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The names and values of the fields of this extension in the stage form.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask import request

from byceps.services.tournament.best_of.settings import (
    BEST_OF,
    get_game_counts_by_round,
    get_stage_game_count,
    ROLE_FINAL,
    ROLE_SEMI,
)


FIELD_PREFIX = 'best_of_'
STAGE_FIELD = FIELD_PREFIX + 'stage'
ROUND_FIELDS = {
    ROLE_SEMI: FIELD_PREFIX + ROLE_SEMI,
    ROLE_FINAL: FIELD_PREFIX + ROLE_FINAL,
}


def get_form_values(stage: Any = None) -> dict[str, str]:
    """Return the values of the fields: posted again after an error, else
    those of the stage (template global)."""
    if request.method == 'POST':
        fields = [(BEST_OF, STAGE_FIELD), *ROUND_FIELDS.items()]
        return {key: request.form.get(name, '') for key, name in fields}

    settings = (stage.settings if stage is not None else None) or {}
    by_round = get_game_counts_by_round(settings)
    stage_count = get_stage_game_count(settings)
    return {
        BEST_OF: str(stage_count) if stage_count is not None else '',
        **{key: str(by_round.get(key, '')) for key in ROUND_FIELDS},
    }
