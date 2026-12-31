"""
byceps.services.tournament.blueprints.admin.tournament_form_helpers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Choices and parsing shared by the forms to create a tournament and to
change its settings.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import re
from typing import Any
import unicodedata
from uuid import UUID

from flask_babel import gettext

from byceps.services.authz import authz_service
from byceps.services.party.models import Party
from byceps.services.tournament.logo_service import (
    get_sponsor_logo_choices,
    get_tournament_logo_choices,
)
from byceps.services.tournament.models import TournamentCategoryID
from byceps.services.tournament.tournament_category_service import (
    get_tournament_categories_for_party,
)
from byceps.services.tournament.tournament_rule_template_service import (
    get_tournament_rule_templates_for_party,
)
from byceps.services.user import user_service
from byceps.services.user.models import UserID
from byceps.util.framework.flash import flash_error
from byceps.util.views import redirect_to


def set_category_choices_for_form(form: Any, party_id: str) -> None:
    categories = get_tournament_categories_for_party(party_id)
    form.set_category_choices(
        [(str(category.id), category.title) for category in categories]
    )


def parse_category_id(
    raw_category_id: str | None,
) -> TournamentCategoryID | None:
    if not raw_category_id:
        return None

    try:
        return TournamentCategoryID(UUID(raw_category_id))
    except ValueError:
        return None


def assert_party_has_categories_or_redirect(party: Party):
    categories = get_tournament_categories_for_party(party.id)
    if categories:
        return None

    flash_error(
        gettext('No categories exist yet. Please create a category first.')
    )
    return redirect_to('.category_index', party_id=party.id)


def set_rules_template_choices_for_form(
    form: Any, party_id: str, *, selected_slug: str | None = None
) -> None:
    rule_templates = get_tournament_rule_templates_for_party(party_id)
    choices = [(template.slug, template.title) for template in rule_templates]
    _insert_missing_choice(choices, selected_slug)
    form.set_rules_template_choices(choices)


def set_tournament_logo_choices_for_form(
    form: Any, *, selected_url: str | None = None
) -> None:
    choices = get_tournament_logo_choices()
    _insert_missing_choice(choices, selected_url)
    form.set_tournament_logo_choices(choices)


def set_sponsor_logo_choices_for_form(
    form: Any, *, selected_url: str | None = None
) -> None:
    choices = get_sponsor_logo_choices()
    _insert_missing_choice(choices, selected_url)
    form.set_sponsor_logo_choices(choices)


def _insert_missing_choice(
    choices: list[tuple[str, str]], selected_value: str | None
) -> None:
    """Keep a selected value visible that is no longer offered."""
    if selected_value and selected_value not in {value for value, _ in choices}:
        choices.insert(
            0,
            (
                selected_value,
                gettext('%(value)s (not found)', value=selected_value),
            ),
        )


def slugify_tournament_title(value: str) -> str:
    normalized = (
        unicodedata.normalize('NFKD', value)
        .encode('ascii', 'ignore')
        .decode('ascii')
    )
    slug = re.sub(r'[^a-z0-9]+', '-', normalized.lower()).strip('-')
    return slug[:60]


def get_available_tournament_admin_users():
    role_ids_by_permission = authz_service.get_assigned_roles_for_permissions()
    role_ids = role_ids_by_permission.get('tournament.admin', set())

    user_ids: set[UserID] = set()
    for role_id in role_ids:
        user_ids.update(authz_service.find_user_ids_for_role(role_id))

    users = user_service.get_users(user_ids, include_avatars=True)
    return sorted(users, key=lambda user: user.screen_name.lower())


def parse_admin_user_ids(
    raw_user_ids: list[str] | None, available_user_ids: set[str]
) -> set[UserID]:
    if not raw_user_ids:
        return set()

    selected_user_ids: set[UserID] = set()
    for raw_user_id in raw_user_ids:
        if raw_user_id not in available_user_ids:
            continue

        try:
            selected_user_ids.add(UserID(UUID(raw_user_id)))
        except ValueError:
            continue

    return selected_user_ids
