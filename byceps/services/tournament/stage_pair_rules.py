"""
byceps.services.tournament.stage_pair_rules
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Whether a stage may take its participants from its source stages: the
pair of types must be allowed (see `stage_pairs`), all sources must be
of the same type, and there are at most two levels (a stage that takes
the best of other stages is no source itself).

Checked only when a stage is created or its sources or its type change –
never when stages are shown, drawn or played, so that existing stages
stay usable.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db

from .dbmodels import DbTournamentStage
from .engines.registry import get_stage_type_spec
from .enum_labels import stage_type_display_name
from .models import StageID, StageType, TournamentID
from .stage_pairs import is_stage_pair_allowed
from .stage_sources import get_source_stage_ids, has_source_link_changed


type _Stages = dict[StageID, DbTournamentStage]


def get_stage_link_refusal(
    tournament_id: TournamentID,
    stage_id: StageID | None,
    stage_type: StageType,
    settings: Mapping[str, Any],
) -> str | None:
    """Return why the stage (a new one, if `stage_id` is `None`) may not
    have these sources and this type, or `None`."""
    db_others = _get_other_db_stages(tournament_id, stage_id)
    sources = [
        db_others[source_id]
        for source_id in get_source_stage_ids(settings)
        if source_id in db_others
    ]
    targets = _find_targets(stage_id, db_others)
    if sources and targets:
        return _too_many_levels_message()

    return _get_sources_refusal(stage_type, sources) or _get_targets_refusal(
        stage_id, stage_type, targets, db_others
    )


def get_stage_change_link_refusal(
    db_stage: DbTournamentStage, stage_type: StageType, settings: dict
) -> str | None:
    """Check the sources only if they or the type change, so that the
    other fields of an existing stage can still be saved."""
    if not has_source_link_changed(
        db_stage.settings_json or {},
        settings,
        type_changed=db_stage.type != stage_type.value,
    ):
        return None

    return get_stage_link_refusal(
        db_stage.tournament_id, db_stage.id, stage_type, settings
    )


def _get_other_db_stages(
    tournament_id: TournamentID, stage_id: StageID | None
) -> _Stages:
    db_stages = db.session.scalars(
        select(DbTournamentStage).filter_by(tournament_id=tournament_id)
    ).all()
    return {
        db_stage.id: db_stage
        for db_stage in db_stages
        if db_stage.id != stage_id
    }


def _find_targets(
    stage_id: StageID | None, db_others: _Stages
) -> list[DbTournamentStage]:
    """Return the stages that take their participants from this one."""
    if stage_id is None:
        return []

    return [
        db_stage
        for db_stage in db_others.values()
        if stage_id in get_source_stage_ids(db_stage.settings_json or {})
    ]


def _get_sources_refusal(
    stage_type: StageType, sources: list[DbTournamentStage]
) -> str | None:
    if not sources:
        return None

    if any(get_source_stage_ids(s.settings_json or {}) for s in sources):
        return _too_many_levels_message()

    return _get_types_refusal(
        {StageType(source.type) for source in sources}, stage_type
    )


def _get_targets_refusal(
    stage_id: StageID | None,
    stage_type: StageType,
    targets: list[DbTournamentStage],
    db_others: _Stages,
) -> str | None:
    """The stages that take their participants from this one see its
    (maybe new) type."""
    for target in targets:
        source_types = _get_source_types(
            target, stage_id, stage_type, db_others
        )
        refusal = _get_types_refusal(source_types, StageType(target.type))
        if refusal is not None:
            return refusal

    return None


def _get_source_types(
    target: DbTournamentStage,
    stage_id: StageID | None,
    stage_type: StageType,
    db_others: _Stages,
) -> set[StageType]:
    types = set()
    for source_id in get_source_stage_ids(target.settings_json or {}):
        if source_id == stage_id:
            types.add(stage_type)
        elif source_id in db_others:
            types.add(StageType(db_others[source_id].type))
    return types


def _get_types_refusal(
    source_types: set[StageType], stage_type: StageType
) -> str | None:
    if len(source_types) > 1:
        return gettext('All source stages must be of the same type.')

    source_type = next(iter(source_types))
    family = get_stage_type_spec(stage_type).family
    if is_stage_pair_allowed(family, source_type, stage_type, by_hand=True):
        return None

    return gettext(
        'A stage of type "%(stage_type)s" cannot take its participants from '
        'a stage of type "%(source_type)s".',
        stage_type=stage_type_display_name(stage_type),
        source_type=stage_type_display_name(source_type),
    )


def _too_many_levels_message() -> str:
    return gettext(
        'At most two levels: a stage that takes the best of other stages '
        'cannot be a source itself.'
    )
