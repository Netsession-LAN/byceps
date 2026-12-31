"""
byceps.services.tournament.blueprints.admin.structure_templates
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The stage templates offered to create the structure of a tournament,
each with a form of its few fields.

The fields of each template carry the template's key as prefix, so the
forms of all templates can be shown on one page.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from byceps.services.tournament.forms.stage_template import (
    stage_template_form_class,
)
from byceps.services.tournament.models import (
    Tournament,
    TournamentMode,
    TournamentStatus,
)
from byceps.services.tournament.stage_template_models import StageTemplate
from byceps.services.tournament.stage_templates import (
    get_default_stage_template,
    get_stage_template,
    get_stage_templates,
)


@dataclass(frozen=True, kw_only=True)
class TemplateChoice:
    template: StageTemplate
    form: Any
    standard_fields: list[Any]
    advanced_fields: list[Any]
    is_selected: bool


def get_offered_modes(tournament: Tournament | None) -> list[TournamentMode]:
    """Return the modes whose templates are offered, the tournament's
    first; a template of another mode changes the mode, which is only
    possible in draft."""
    if tournament is None:
        return [TournamentMode.duel, TournamentMode.ffa]

    if tournament.status != TournamentStatus.draft:
        return [tournament.mode]

    others = [mode for mode in TournamentMode if mode != tournament.mode]
    return [tournament.mode, *others]


def get_offered_templates(
    tournament: Tournament | None,
) -> list[StageTemplate]:
    return [
        template
        for mode in get_offered_modes(tournament)
        for template in get_stage_templates(mode)
    ]


def find_offered_template(
    tournament: Tournament | None, key: str | None
) -> StageTemplate | None:
    template = get_stage_template(key or '')
    if template is None or template not in get_offered_templates(tournament):
        return None
    return template


def get_preselected_key(tournament: Tournament | None) -> str | None:
    mode = tournament.mode if tournament is not None else TournamentMode.duel
    template = get_default_stage_template(mode)
    return template.key if template is not None else None


def build_template_form(
    template: StageTemplate,
    participant_limit: int | None,
    formdata: Any = None,
) -> Any:
    form_class = stage_template_form_class(template.make_fields())
    return form_class(
        formdata=formdata,
        data=template.default_values(participant_limit),
        prefix=template.key,
    )


def get_template_values(template: StageTemplate, form: Any) -> dict[str, Any]:
    """Return the entered values by field name (without prefix)."""
    return {name: form[name].data for name in template.make_fields()}


def build_template_choices(
    tournament: Tournament,
    selected_key: str | None = None,
    erroneous_form: Any = None,
) -> list[TemplateChoice]:
    """Return the offered templates with their forms."""
    selected_key = selected_key or get_preselected_key(tournament)
    choices = []
    for template in get_offered_templates(tournament):
        is_selected = template.key == selected_key
        form = (
            erroneous_form
            if is_selected and erroneous_form is not None
            else build_template_form(template, tournament.participant_limit)
        )
        choices.append(_build_choice(template, form, is_selected))
    return choices


def _build_choice(
    template: StageTemplate, form: Any, is_selected: bool
) -> TemplateChoice:
    names = list(template.make_fields())
    return TemplateChoice(
        template=template,
        form=form,
        standard_fields=[
            form[name] for name in names if name not in template.advanced_fields
        ],
        advanced_fields=[
            form[name] for name in names if name in template.advanced_fields
        ],
        is_selected=is_selected,
    )
