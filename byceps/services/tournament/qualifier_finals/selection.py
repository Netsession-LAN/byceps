"""
byceps.services.tournament.qualifier_finals.selection
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The qualifiers of a stage that is seeded by rank or fills missing
places with byes. It selects as the core does (the best of each source
stage, or of each of its groups, in the order of the source stages),
with two differences:

- With `fill_missing_with_byes`, a source with fewer ranked
    participants than the top count gives those it has, instead of
    refusing the draw. The bracket then gets byes for the best seeds.
- With `qualifier_seeding = by_rank`, the qualifiers are ordered by
    rank (see `seeding`) instead of by source.

A participant who qualified more than once is refused by name, as in
the core.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from itertools import chain

from flask_babel import gettext

from byceps.services.tournament.dbmodels import DbTournamentStage
from byceps.services.tournament.models import (
    Participant,
    ParticipantID,
    Stage,
    TournamentID,
)
from byceps.services.tournament.participant_sources import (
    ParticipantSelector,
    ParticipantSourceRequest,
)
from byceps.services.tournament.qualifier_ranking import (
    get_effective_qualifier_top_n_for_source_stage,
    get_ranked_participant_ids_by_group_for_stage,
)
from byceps.services.tournament.qualifier_selection import (
    _get_qualifier_selection_mode,
    _select_qualified_ready_participants,
)
from byceps.services.tournament.qualifier_selection_parts import (
    _get_source_stage_ids,
    _load_source_stages,
    _participants_in_order,
    _refuse_qualified_twice,
    _require_enough_qualified,
    _source_stage_error,
)
from byceps.services.tournament.stage_builder_settings import (
    is_stage_builder_v1_main_stage,
)
from byceps.services.tournament.stage_ranking import (
    get_ranked_participant_ids_for_stage,
)
from byceps.util.result import Err, Ok, Result

from .seeding import seed_by_rank
from .settings import fills_missing_with_byes, seeds_by_rank


def find_stage_selector(stage: Stage) -> ParticipantSelector | None:
    """Choose this selector for the stages that need it."""
    if fills_missing_with_byes(stage.settings) or seeds_by_rank(stage.settings):
        return select_qualifiers

    return None


def select_qualifiers(
    request: ParticipantSourceRequest,
) -> Result[list[Participant], str]:
    stage = request.stage
    ranked_lists_result = collect_ranked_lists(stage, request.tournament_id)
    if ranked_lists_result.is_err():
        return Err(ranked_lists_result.unwrap_err())
    ranked_lists = ranked_lists_result.unwrap()

    participant_ids = (
        seed_by_rank(ranked_lists)
        if seeds_by_rank(stage.settings)
        else list(chain.from_iterable(ranked_lists))
    )
    twice_result = _refuse_qualified_twice(request.party_id, participant_ids)
    if twice_result.is_err():
        return Err(twice_result.unwrap_err())

    participants = _select_qualified_ready_participants(
        _participants_in_order(request.party_id, participant_ids),
        is_stage_builder_v1_stage=is_stage_builder_v1_main_stage(stage),
    )
    return _require_enough_qualified(participants)


def collect_ranked_lists(
    stage: Stage, tournament_id: TournamentID
) -> Result[list[list[ParticipantID]], str]:
    """Return the qualifiers of each source stage (or of each of its
    groups), best first, in the order of the source stages."""
    source_stages_result = _get_source_stage_ids(stage).and_then(
        lambda source_stage_ids: _load_source_stages(
            tournament_id, source_stage_ids
        )
    )
    if source_stages_result.is_err():
        return Err(source_stages_result.unwrap_err())

    selection_mode_result = _get_qualifier_selection_mode(stage)
    if selection_mode_result.is_err():
        return Err(selection_mode_result.unwrap_err())

    ranked_lists: list[list[ParticipantID]] = []
    for db_source_stage in source_stages_result.unwrap():
        lists_result = _collect_of_source(
            stage,
            db_source_stage,
            tournament_id,
            selection_mode_result.unwrap(),
        )
        if lists_result.is_err():
            return Err(lists_result.unwrap_err())
        ranked_lists.extend(lists_result.unwrap())
    return Ok(ranked_lists)


def _collect_of_source(
    stage: Stage,
    db_source_stage: DbTournamentStage,
    tournament_id: TournamentID,
    selection_mode: str,
) -> Result[list[list[ParticipantID]], str]:
    top_n_result = get_effective_qualifier_top_n_for_source_stage(
        stage, db_source_stage, tournament_id, selection_mode=selection_mode
    )
    if top_n_result.is_err():
        return Err(
            gettext(
                'Source stage "%(name)s": %(message)s',
                name=db_source_stage.name,
                message=top_n_result.unwrap_err(),
            )
        )
    top_n = top_n_result.unwrap()

    ranked_lists_result = _rank_source(
        db_source_stage, tournament_id, selection_mode
    )
    if ranked_lists_result.is_err():
        return _source_stage_error(
            db_source_stage, ranked_lists_result.unwrap_err()
        )

    ranked_lists = ranked_lists_result.unwrap()
    if not fills_missing_with_byes(stage.settings):
        for ranked in ranked_lists:
            if len(ranked) < top_n:
                return Err(
                    _too_few_ranked(
                        db_source_stage, selection_mode, ranked, top_n
                    )
                )
    return Ok([ranked[:top_n] for ranked in ranked_lists])


def _rank_source(
    db_source_stage: DbTournamentStage,
    tournament_id: TournamentID,
    selection_mode: str,
) -> Result[list[list[ParticipantID]], str]:
    if selection_mode == 'per_group':
        return get_ranked_participant_ids_by_group_for_stage(
            db_source_stage.id, tournament_id
        )

    return get_ranked_participant_ids_for_stage(
        db_source_stage.id, tournament_id
    ).map(lambda ranked: [ranked])


def _too_few_ranked(
    db_source_stage: DbTournamentStage,
    selection_mode: str,
    ranked: list[ParticipantID],
    top_n: int,
) -> str:
    """The message of the core for a source with too few ranked
    participants."""
    if selection_mode == 'per_group':
        return gettext(
            'Source stage "%(name)s" has a group with only '
            '%(count)s ranked participants, but the top '
            '%(top_n)s per group are required.',
            name=db_source_stage.name,
            count=len(ranked),
            top_n=top_n,
        )

    return gettext(
        'Source stage "%(name)s" has only %(count)s ranked '
        'participants, but the top %(top_n)s are required.',
        name=db_source_stage.name,
        count=len(ranked),
        top_n=top_n,
    )
