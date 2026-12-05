"""
byceps.services.tournament.stage_templates
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The stage templates to choose from when the structure of a tournament
is set up.

The core registers its templates; extensions can add more (e.g. for a
preliminary round type of their own).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .extensions import load_extensions
from .models import TournamentMode
from .stage_template_models import StageTemplate
from .stage_templates_core import CORE_STAGE_TEMPLATES


_templates: list[StageTemplate] = []


def register_stage_template(template: StageTemplate) -> None:
    if any(existing.key == template.key for existing in _templates):
        raise ValueError(
            f'Stage template "{template.key}" is already registered.'
        )

    _templates.append(template)


def get_stage_templates(mode: TournamentMode) -> list[StageTemplate]:
    """Return the templates of the tournament mode, in registration
    order."""
    load_extensions()
    return [template for template in _templates if template.mode == mode]


def get_stage_template(key: str) -> StageTemplate | None:
    load_extensions()
    return next(
        (template for template in _templates if template.key == key), None
    )


def get_default_stage_template(mode: TournamentMode) -> StageTemplate | None:
    templates = get_stage_templates(mode)
    return next(
        (template for template in templates if template.is_default),
        templates[0] if templates else None,
    )


for _template in CORE_STAGE_TEMPLATES:
    register_stage_template(_template)
