"""
byceps.services.tournament.blueprints.site.hand_stage_tabs
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A tournament of several elimination stages added by hand (without the
stage builder) – e.g. preliminary brackets, each for a part of the
field, and a main bracket of their qualifiers – shows one stage per tab
on its bracket and match overview pages, instead of one bracket of the
matches of all stages.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.tournament.models import MatchState, StageType

from .stage_tabs import build_stage_tab_rows


_HAND_STAGE_TYPES = frozenset(
    {StageType.single_elimination, StageType.double_elimination}
)


def get_hand_tab_stages(stages) -> list:
    """Return the stages to show one per tab, in their order, or none if
    the tournament is shown as before.

    Only tournaments of two or more elimination stages without the stage
    builder qualify.
    """
    if len(stages) < 2:
        return []
    if any(_is_builder_stage(stage) for stage in stages):
        return []
    if not all(stage.type in _HAND_STAGE_TYPES for stage in stages):
        return []
    return sorted(stages, key=lambda stage: stage.order_no)


def _is_builder_stage(stage) -> bool:
    return bool((stage.settings or {}).get('builder_kind'))


def build_hand_stage_tabs(stages, sections_by_stage) -> list[dict]:
    """Return one tab per stage with the sections of that stage."""
    return [
        {'key': str(stage.id), 'title': stage.name, 'sections': sections}
        for stage, sections in zip(stages, sections_by_stage, strict=True)
    ]


def select_hand_stage_tab(tabs, requested_key, matches) -> dict | None:
    """Return the requested tab, else the first stage that is being
    played, else the last stage that has been played."""
    if not tabs:
        return None

    for tab in tabs:
        if tab['key'] == requested_key:
            return tab

    return _select_default_tab(tabs, matches)


def _select_default_tab(tabs, matches) -> dict:
    in_play = _tabs_of_stages(
        tabs, (m for m in matches if m.state != MatchState.completed)
    )
    if in_play:
        return in_play[0]

    played = _tabs_of_stages(tabs, matches)
    return played[-1] if played else tabs[0]


def _tabs_of_stages(tabs, matches) -> list[dict]:
    """Return the tabs of the stages of the matches."""
    stage_keys = {str(match.stage_id) for match in matches}
    return [tab for tab in tabs if tab['key'] in stage_keys]


def build_hand_stage_tab_context(
    endpoint, slug, tabs, requested_key, matches
) -> tuple[list[dict], list[dict]]:
    """Return the sections of the selected tab and the tab rows."""
    selected = select_hand_stage_tab(tabs, requested_key, matches)
    if selected is None:
        return [], []

    tab_rows = build_stage_tab_rows(endpoint, slug, tabs, selected)
    return selected['sections'], tab_rows
