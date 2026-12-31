"""
byceps.services.tournament.blueprints.admin.settings_general
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Settings section "General": title, subtitle, game, category, logo,
rule template and start.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask_babel import gettext

from byceps.services.tournament.forms.tournament_settings import (
    GeneralSettingsForm,
)
from byceps.util.result import Err, Ok, Result

from .routes_tournament_form_checks import (
    is_invalid_tournament_logo_url,
    stripped_or_none,
)
from .settings_section import (
    local_or_none,
    SectionChanges,
    SettingsSection,
    utc_or_none,
)
from .tournament_form_helpers import (
    parse_category_id,
    set_category_choices_for_form,
    set_rules_template_choices_for_form,
    set_tournament_logo_choices_for_form,
)


def _form_data(tournament: Any, context: dict[str, Any]) -> dict[str, Any]:
    return {
        'title': tournament.title,
        'subtitle': tournament.subtitle,
        'game': tournament.game,
        'category_id': str(tournament.category_id),
        'tournament_logo_url': tournament.logo_url,
        'rules_template_slug': tournament.rules_page_slug,
        'starts_at': local_or_none(tournament.starts_at),
    }


def _prepare(form: Any, party_id: Any, tournament: Any) -> None:
    set_category_choices_for_form(form, party_id)
    set_tournament_logo_choices_for_form(form, selected_url=tournament.logo_url)
    set_rules_template_choices_for_form(
        form, party_id, selected_slug=tournament.rules_page_slug
    )


def _parse(form: Any, tournament: Any) -> Result[SectionChanges, str]:
    logo_url = stripped_or_none(form.tournament_logo_url.data)
    if is_invalid_tournament_logo_url(logo_url):
        return Err(gettext('Invalid tournament logo selected.'))

    category_id = parse_category_id(form.category_id.data)
    if category_id is None:
        return Err(gettext('Please select a valid category.'))

    return Ok(
        SectionChanges(
            values={
                'title': form.title.data,
                'subtitle': form.subtitle.data,
                'game': form.game.data,
                'logo_url': logo_url,
                'rules_page_slug': form.rules_template_slug.data,
                'starts_at': utc_or_none(form.starts_at.data),
            },
            category_id=category_id,
        )
    )


GENERAL_SECTION = SettingsSection(
    name='general',
    label=lambda: gettext('General'),
    form_class=GeneralSettingsForm,
    form_data=_form_data,
    prepare=_prepare,
    parse=_parse,
)
