"""
byceps.services.tournament.blueprints.extension_points
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Places where extensions (see `byceps.services.tournament.extensions`)
add to the pages of the tournament blueprints.

Extensions register their additions while the blueprints are set up.
Templates of the core include the partials that extensions added to a
template slot (see `TEMPLATE_SLOTS`), and optional partials of
extensions with `{% include … ignore missing %}`; this module provides
the data for them.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from flask import url_for

from byceps.util.navigation import Navigation
from byceps.util.result import Ok, Result


ContextProvider = Callable[..., dict[str, Any]]


# Places in the templates of the core where extensions can add partials.
# Each partial is rendered with the context of the page.
TEMPLATE_SLOTS = frozenset(
    [
        # admin: tournament detail page
        'admin.tournament.tab_links',  # in the list of tabs
        'admin.tournament.tabs',  # after the content of the tabs
        'admin.tournament.participants',  # at the end of the tab
        'admin.tournament.stages',  # at the end of the tab
        # admin: matches
        'admin.tournament.matches.actions',  # actions of a row, Matches tab
        'admin.tournament.match.actions',  # actions on the page of a match
        # admin: form of a stage
        'admin.tournament.stage_form.qualifiers',  # with the qualifier settings
        'admin.tournament.stage_form.advanced',  # in the section "Advanced"
        # admin: settings tab of a tournament
        'admin.tournament.settings',  # at the end of the tab
        'admin.tournament.settings.registration',  # in the registration section
        # site: overview page of a tournament
        'site.tournament.registration',  # in the registration box
        'site.tournament.participation',  # in the box of the own entry
        'site.tournament.overview',  # after the participants
    ]
)


@dataclass(frozen=True, kw_only=True)
class AdminNavItem:
    """An item of the admin main navigation of the tournaments of a party."""

    endpoint: str  # takes `party_id` as its only argument
    label: Callable[[], str]
    id: str
    required_permission: str


@dataclass(frozen=True, kw_only=True)
class WorklistRow:
    """A row of the work list on the overview of a tournament: what is
    to be done, how far it is, and the action for it.

    An action is a link (`get`) or a button that posts a form without
    fields (`post`) to the endpoint with its URL arguments. If it is not
    possible now, `refusal` says why; the page shows that instead of the
    action.
    """

    title: str
    text: str
    state: str | None = None
    state_class: str | None = None
    action_label: str | None = None
    action_endpoint: str | None = None
    action_args: dict[str, Any] = field(default_factory=dict)
    action_method: str = 'get'
    refusal: str | None = None


# Settings of extensions in the stage form (their fields go into a slot
# of the form): called with the posted form data and the settings the
# core has read from it; return the settings to store, or an error
# message.
StageFormSettingsParser = Callable[
    [Any, dict[str, Any]], Result[dict[str, Any], str]
]


# Rows of extensions for the work list: called with the party ID, the
# tournament and the context of the page; return a list of rows.
WorklistRowProvider = Callable[[Any, Any, dict[str, Any]], list[WorklistRow]]


_admin_nav_items: list[AdminNavItem] = []
_tournament_view_tabs: set[str] = set()
_tournament_view_context_providers: list[ContextProvider] = []
_worklist_row_providers: list[WorklistRowProvider] = []
_site_index_context_providers: list[ContextProvider] = []
_site_tournament_context_providers: list[ContextProvider] = []
_slot_templates: dict[str, list[str]] = {}
_stage_form_settings_parsers: list[StageFormSettingsParser] = []


# templates


def add_slot_template(slot: str, template_name: str) -> None:
    """Render the template in that slot of the core's templates."""
    if slot not in TEMPLATE_SLOTS:
        raise ValueError(f'Unknown template slot "{slot}".')

    _slot_templates.setdefault(slot, []).append(template_name)


def get_slot_templates(slot: str) -> list[str]:
    """Return the templates added to the slot (template global)."""
    return list(_slot_templates.get(slot, []))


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


def add_worklist_row_provider(provider: WorklistRowProvider) -> None:
    """Add rows to the work list on the overview of a tournament."""
    _worklist_row_providers.append(provider)


def collect_worklist_rows(
    party_id: Any, tournament: Any, context: dict[str, Any]
) -> list[WorklistRow]:
    rows: list[WorklistRow] = []
    for provider in _worklist_row_providers:
        rows.extend(provider(party_id, tournament, context))
    return rows


# admin: form of a stage


def add_stage_form_settings_parser(parser: StageFormSettingsParser) -> None:
    """Let the parser read the extension's fields of the stage form."""
    _stage_form_settings_parsers.append(parser)


def parse_stage_form_settings(
    form_data: Any, settings: dict[str, Any]
) -> Result[dict[str, Any], str]:
    """Return the settings with those of the extensions, or the first
    error."""
    for parser in _stage_form_settings_parsers:
        parser_result = parser(form_data, settings)
        if parser_result.is_err():
            return parser_result
        settings = parser_result.unwrap()
    return Ok(settings)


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


# site: overview page of a tournament


def add_site_tournament_context_provider(provider: ContextProvider) -> None:
    """Add template context to the overview page of a tournament.

    The provider is called with the party ID and the tournament; it
    returns additional context.
    """
    _site_tournament_context_providers.append(provider)


def collect_site_tournament_context(
    party_id: Any, tournament: Any
) -> dict[str, Any]:
    return _collect(_site_tournament_context_providers, party_id, tournament)


def _collect(providers: list[ContextProvider], *args: Any) -> dict[str, Any]:
    context: dict[str, Any] = {}
    for provider in providers:
        context.update(provider(*args))
    return context
