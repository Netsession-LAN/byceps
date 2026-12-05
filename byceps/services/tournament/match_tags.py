"""
byceps.services.tournament.match_tags
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What extensions add to a match: short tags shown next to its label
(e.g. the format of the match) and display settings offered by the API
(see `DISPLAY_SETTING_KEYS` of the API serializers).

By default, a match has neither. Extensions can register providers; a
provider returns tags (or settings) for some matches and nothing for
the others.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .extensions import load_extensions
from .models import MatchID, StageID


@dataclass(frozen=True, kw_only=True)
class MatchRef:
    """The match a tag or check is about."""

    id: MatchID
    stage_id: StageID
    round_no: int


MatchTagProvider = Callable[[MatchRef], list[str]]
MatchDisplaySettingsProvider = Callable[[MatchRef], dict[str, Any]]


_tag_providers: list[MatchTagProvider] = []
_display_settings_providers: list[MatchDisplaySettingsProvider] = []


def register_match_tag_provider(provider: MatchTagProvider) -> None:
    _tag_providers.append(provider)


def register_match_display_settings_provider(
    provider: MatchDisplaySettingsProvider,
) -> None:
    _display_settings_providers.append(provider)


def to_match_ref(match: Any) -> MatchRef:
    """Return the reference to a match (any object with `id`,
    `stage_id` and `round_no`)."""
    return MatchRef(
        id=match.id, stage_id=match.stage_id, round_no=match.round_no
    )


def get_match_tags(match: Any) -> list[str]:
    """Return the tags of the match, in the order of the providers
    (template global)."""
    load_extensions()
    if not _tag_providers or match is None:
        return []

    match_ref = to_match_ref(match)
    tags: list[str] = []
    for provider in _tag_providers:
        tags.extend(provider(match_ref))
    return tags


def get_match_display_settings(match: Any) -> dict[str, Any]:
    """Return the display settings that extensions offer for the match;
    an earlier provider wins."""
    load_extensions()
    if not _display_settings_providers:
        return {}

    match_ref = to_match_ref(match)
    settings: dict[str, Any] = {}
    for provider in _display_settings_providers:
        for key, value in provider(match_ref).items():
            settings.setdefault(key, value)
    return settings
