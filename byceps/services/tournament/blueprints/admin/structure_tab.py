"""
byceps.services.tournament.blueprints.admin.structure_tab
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The context of the tab "Structure": the template choice of a
tournament without stages, otherwise the chain of its stages.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask import request

from byceps.services.tournament.models import Stage, Tournament
from byceps.services.tournament.stage_chain import build_stage_chain
from byceps.services.tournament.stage_structure_service import (
    get_structure_removal_refusal,
)

from .structure_templates import build_template_choices


def build_structure_tab(
    tournament: Tournament, stages: list[Stage]
) -> dict[str, Any]:
    if not stages:
        return {
            'cards': [],
            'template_choices': build_template_choices(
                tournament, request.args.get('template')
            ),
            'removal_refusal': None,
        }

    return {
        'cards': build_stage_chain(stages),
        'template_choices': [],
        'removal_refusal': get_structure_removal_refusal(tournament, stages),
    }
