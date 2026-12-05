"""
byceps.services.tournament.blueprints.extension_points
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Places where extensions (see `byceps.services.tournament.extensions`)
add to the pages of the tournament blueprints.

Extensions register their additions while the blueprints are set up.
Templates of the core include optional partials of extensions with
`{% include … ignore missing %}`; this module provides the data for
them.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from flask import url_for

from byceps.util.navigation import Navigation
from byceps.util.result import Result


ContextProvider = Callable[..., dict[str, Any]]


@dataclass(frozen=True, kw_only=True)
class AdminNavItem:
    """An item of the admin main navigation of the tournaments of a party."""

    endpoint: str  # takes `party_id` as its only argument
    label: Callable[[], str]
    id: str
    required_permission: str


@dataclass(frozen=True, kw_only=True)
class WizardDetailsExtension:
    """Additional fields of the details step of the creation wizard."""

    # Fields to add to the details form.
    form_mixin: type
    # Fill in choices and (if no form was submitted) the values from the
    # wizard state: `(party_id, form, state, *, submitted) -> None`
    prepare_form: Callable[..., None]
    # Check the submitted fields; return the values to store in the wizard
    # state, or an error message: `(party_id, form) -> Result`
    parse_form: Callable[[Any, Any], Result[dict[str, Any], str]]
    # Apply the values after the tournament was created:
    # `(party_id, tournament_id, state) -> None`
    apply_to_created_tournament: Callable[[Any, Any, dict[str, Any]], None]


_admin_nav_items: list[AdminNavItem] = []
_tournament_view_tabs: set[str] = set()
_tournament_view_context_providers: list[ContextProvider] = []
_wizard_details_extensions: list[WizardDetailsExtension] = []
_site_index_context_providers: list[ContextProvider] = []


# admin: main navigation


def add_admin_nav_item(item: AdminNavItem) -> None:
    _admin_nav_items.append(item)


def add_admin_nav_items(navigation: Navigation, party_id: Any) -> Navigation:
    """Add the extensions' items to the navigation (template global)."""
    for item in _admin_nav_items:
        navigation.add_item(
            url_for(item.endpoint, party_id=party_id),
            item.label(),
            id=item.id,
            required_permission=item.required_permission,
        )
    return navigation


# admin: tournament detail page


def add_tournament_view_tab(name: str) -> None:
    """Allow `name` as the `tab` argument of the tournament detail page."""
    _tournament_view_tabs.add(name)


def get_tournament_view_tabs() -> set[str]:
    return set(_tournament_view_tabs)


def add_tournament_view_context_provider(provider: ContextProvider) -> None:
    """Add template context to the tournament detail page.

    The provider is called with the party ID, the tournament and the
    context collected so far; it returns additional context.
    """
    _tournament_view_context_providers.append(provider)


def collect_tournament_view_context(
    party_id: Any, tournament: Any, context: dict[str, Any]
) -> dict[str, Any]:
    return _collect(
        _tournament_view_context_providers, party_id, tournament, context
    )


# admin: creation wizard


def add_wizard_details_extension(extension: WizardDetailsExtension) -> None:
    _wizard_details_extensions.append(extension)


def get_wizard_details_extensions() -> list[WizardDetailsExtension]:
    return list(_wizard_details_extensions)


# site: tournament index


def add_site_index_context_provider(provider: ContextProvider) -> None:
    """Add template context to the tournament index page.

    The provider is called with the party ID and the IDs of the listed
    tournaments; it returns additional context.
    """
    _site_index_context_providers.append(provider)


def collect_site_index_context(
    party_id: Any, tournament_ids: set[Any]
) -> dict[str, Any]:
    return _collect(_site_index_context_providers, party_id, tournament_ids)


def _collect(providers: list[ContextProvider], *args: Any) -> dict[str, Any]:
    context: dict[str, Any] = {}
    for provider in providers:
        context.update(provider(*args))
    return context
