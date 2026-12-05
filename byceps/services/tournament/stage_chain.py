"""
byceps.services.tournament.stage_chain
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The stages of a tournament as a chain read forwards: which stage takes
the best of which, and how many advance.

The links come from the settings of the stage that takes the
participants (the target); nothing is stored differently. The group or
round stages a preliminary round of the stage builder has been split
into belong to the card of that preliminary round.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from .models import Stage
from .stage_chain_links import StageChainLink, build_link
from .stage_sources import get_source_stage_ids


_CHILD_STAGE_ID_KEYS = (
    'builder_materialized_stage_ids',
    'builder_materialized_group_stage_ids',
)


@dataclass(frozen=True, kw_only=True)
class StageChainCard:
    stage: Stage
    # the group or round stages of a split preliminary round
    children: list[Stage] = field(default_factory=list)
    sources: list[Stage] = field(default_factory=list)
    targets: list[StageChainLink] = field(default_factory=list)
    # `False`: one of several stages without a link to the others
    is_connected: bool = True


def build_stage_chain(stages: list[Stage]) -> list[StageChainCard]:
    """Return the cards of the stages, in order."""
    ordered = sorted(stages, key=lambda stage: stage.order_no)
    stages_by_id = {str(stage.id): stage for stage in ordered}
    container_ids = _get_container_ids_by_child_id(ordered, stages_by_id)
    top_level = _get_top_level_stages(ordered, container_ids)
    sources_by_id = _get_sources_by_stage_id(
        top_level, stages_by_id, container_ids
    )
    cards = [
        _build_card(stage, top_level, stages_by_id, sources_by_id)
        for stage in top_level
    ]
    if len(cards) < 2:
        return cards

    return list(map(_with_connection, cards))


def _get_child_stage_ids(stage: Stage) -> list[str]:
    settings = stage.settings or {}
    if settings.get('builder_role') == 'main':
        # The main stage names the groups it takes from, too.
        return []

    raw_ids = next(
        (settings[key] for key in _CHILD_STAGE_ID_KEYS if settings.get(key)),
        [],
    )
    return list(map(str, filter(None, raw_ids)))


def _get_container_ids_by_child_id(
    stages: list[Stage], stages_by_id: Mapping[str, Stage]
) -> dict[str, str]:
    container_ids = {}
    for stage in stages:
        for child_id in _get_child_stage_ids(stage):
            container_ids[child_id] = str(stage.id)
    return {
        child_id: container_id
        for child_id, container_id in container_ids.items()
        if child_id in stages_by_id
    }


def _get_top_level_stages(
    stages: list[Stage], container_ids: Mapping[str, str]
) -> list[Stage]:
    return [stage for stage in stages if str(stage.id) not in container_ids]


def _get_sources_by_stage_id(
    stages: list[Stage],
    stages_by_id: Mapping[str, Stage],
    container_ids: Mapping[str, str],
) -> dict[str, list[Stage]]:
    return {
        str(stage.id): _get_sources(stage, stages_by_id, container_ids)
        for stage in stages
    }


def _get_sources(
    stage: Stage,
    stages_by_id: Mapping[str, Stage],
    container_ids: Mapping[str, str],
) -> list[Stage]:
    sources: list[Stage] = []
    for source_id in get_source_stage_ids(stage.settings or {}):
        card_id = container_ids.get(str(source_id), str(source_id))
        source = stages_by_id.get(card_id)
        if source is not None and source not in sources:
            sources.append(source)
    return sources


def _build_card(
    stage: Stage,
    top_level: list[Stage],
    stages_by_id: Mapping[str, Stage],
    sources_by_id: Mapping[str, list[Stage]],
) -> StageChainCard:
    children = [
        stages_by_id[child_id]
        for child_id in _get_child_stage_ids(stage)
        if child_id in stages_by_id
    ]
    targets = [
        build_link(target, has_children=bool(children))
        for target in top_level
        if stage in sources_by_id[str(target.id)]
    ]
    return StageChainCard(
        stage=stage,
        children=children,
        sources=sources_by_id[str(stage.id)],
        targets=targets,
    )


def _with_connection(card: StageChainCard) -> StageChainCard:
    if card.sources or card.targets:
        return card

    return replace(card, is_connected=False)
