"""
byceps.services.tournament.stage_chain_links
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

How many advance from one stage into a following one, as the settings
of the following stage (the target) say.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .models import Stage


@dataclass(frozen=True, kw_only=True)
class StageChainLink:
    """A stage that takes the best of another one."""

    target: Stage
    # `None`: as many as the target holds (set by the stage builder)
    top_n: int | None
    per_group: bool
    per_match: bool
    # the count can be changed (a plain "best N" selection)
    is_adjustable: bool


def build_link(target: Stage, *, has_children: bool) -> StageChainLink:
    """Return the link into the target; `has_children`: the source has
    been split into groups."""
    settings = target.settings or {}
    if settings.get('participant_source_mode') == 'stage_match_qualifiers':
        return StageChainLink(
            target=target,
            top_n=_get_count(settings, 'qualifier_top_n_per_match'),
            per_group=False,
            per_match=True,
            is_adjustable=False,
        )

    is_automatic = bool(settings.get('builder_auto_qualifier_count'))
    is_per_group = settings.get('qualifier_selection_mode') == 'per_group'
    return StageChainLink(
        target=target,
        top_n=None if is_automatic else _get_count(settings, 'qualifier_top_n'),
        per_group=is_per_group or has_children,
        per_match=False,
        is_adjustable=True,
    )


def _get_count(settings: Mapping[str, Any], key: str) -> int:
    try:
        return max(1, int(settings.get(key) or 1))
    except TypeError, ValueError:
        return 1
