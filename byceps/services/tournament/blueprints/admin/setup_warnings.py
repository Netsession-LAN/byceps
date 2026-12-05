"""
byceps.services.tournament.blueprints.admin.setup_warnings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Warnings on the overview of a tournament about settings that will fail
later: check-in times that do not fit, and stages that cannot be
generated with the current number of ready participants.

Only stages without matches are looked at; once a stage is drawn, the
warning is no longer of any use.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext, ngettext

from byceps.services.tournament import domain_service
from byceps.services.tournament.checkin_time_rules import (
    get_checkin_times_error,
)
from byceps.services.tournament.models import StageType, TournamentStatus
from byceps.services.tournament.round_robin_builder import (
    resolve_round_robin_builder_plan,
)
from byceps.services.tournament.stage_builder_settings import (
    get_stage_builder_main_stage_size,
    is_stage_builder_v1_main_stage,
    is_stage_builder_v1_preliminary_stage,
)


_OPEN_STATUSES = frozenset([TournamentStatus.draft, TournamentStatus.live])


def collect_setup_warnings(
    tournament, stages, participants, matches
) -> list[str]:
    """Return the warnings for the overview of the tournament."""
    if tournament.status not in _OPEN_STATUSES:
        return []

    warnings = []
    checkin_error = get_checkin_times_error(
        tournament.checkin_open_at,
        tournament.checkin_close_at,
        tournament.starts_at,
    )
    if checkin_error is not None:
        warnings.append(
            gettext(
                'The check-in times do not fit: %(error)s', error=checkin_error
            )
        )

    ready_count = len(domain_service.select_ready_participants(participants))
    drawn_stage_ids = {match.stage_id for match in matches}
    for stage in stages:
        if stage.id in drawn_stage_ids:
            continue
        warning = _get_stage_warning(stage, stages, ready_count)
        if warning is not None:
            warnings.append(warning)
    return warnings


def _get_stage_warning(stage, stages, ready_count: int) -> str | None:
    if is_stage_builder_v1_main_stage(stage):
        return _get_flatout2_main_stage_warning(
            stage, stages
        ) or _get_main_stage_warning(stage, ready_count)
    if is_stage_builder_v1_preliminary_stage(stage):
        return _get_group_preliminary_warning(stage, ready_count)
    return _get_qualifier_count_warning(stage, ready_count)


def _get_flatout2_main_stage_warning(stage, stages) -> str | None:
    """A FlatOut 2 main stage after another type of preliminary round is
    not generated automatically, its matches need hosts."""
    if stage.type != StageType.ffa_flatout2_single_elimination:
        return None
    preliminary_id = str(stage.settings.get('builder_preliminary_stage_id'))
    preliminary = next((s for s in stages if str(s.id) == preliminary_id), None)
    if (
        preliminary is None
        or preliminary.type == StageType.ffa_flatout2_single_elimination
    ):
        return None

    return gettext(
        'The main stage "%(name)s" (FlatOut 2) is not generated '
        'automatically after the preliminary round: generate it by hand '
        'and choose the hosts.',
        name=stage.name,
    )


def _get_main_stage_warning(stage, ready_count: int) -> str | None:
    """A main stage without preliminary takes at most its size."""
    size = get_stage_builder_main_stage_size(stage)
    has_preliminary = bool(stage.settings.get('builder_preliminary_stage_id'))
    if has_preliminary or size is None or ready_count <= size:
        return None

    return gettext(
        '%(count)s participants are ready, but the main stage "%(name)s" '
        'takes only %(size)s and there is no preliminary round.',
        count=ready_count,
        name=stage.name,
        size=size,
    )


def _get_group_preliminary_warning(stage, ready_count: int) -> str | None:
    """Groups need enough participants per group."""
    size = get_stage_builder_main_stage_size(stage)
    if (
        stage.type != StageType.round_robin_groups
        or size is None
        or ready_count <= size
    ):
        return None

    plan_result = resolve_round_robin_builder_plan(
        participant_count=ready_count,
        main_stage_size=size,
        round_robin_builder_mode=stage.settings.get('builder_round_robin_mode'),
        round_robin_group_count=stage.settings.get(
            'builder_round_robin_group_count'
        ),
    )
    if plan_result.is_ok():
        return None

    return gettext(
        'With %(count)s ready participants, the preliminary round "%(name)s" '
        'cannot be generated: %(error)s',
        count=ready_count,
        name=stage.name,
        error=plan_result.unwrap_err(),
    )


def _get_qualifier_count_warning(stage, ready_count: int) -> str | None:
    """A stage cannot take more qualifiers than there are participants."""
    settings = stage.settings or {}
    if settings.get('participant_source_mode') != 'stage_qualifiers':
        return None
    if settings.get('qualifier_selection_mode', 'per_stage') != 'per_stage':
        return None

    top_n = _get_top_n(settings)
    source_count = len(settings.get('qualifier_source_stage_ids') or [])
    if top_n is None or top_n * max(source_count, 1) <= ready_count:
        return None

    return ngettext(
        'Stage "%(name)s" takes the top %(top_n)s of each source stage, but '
        'only %(num)s participant is ready.',
        'Stage "%(name)s" takes the top %(top_n)s of each source stage, but '
        'only %(num)s participants are ready.',
        ready_count,
        name=stage.name,
        top_n=top_n,
    )


def _get_top_n(settings) -> int | None:
    try:
        return int(settings.get('qualifier_top_n', 1))
    except TypeError, ValueError:
        return None
