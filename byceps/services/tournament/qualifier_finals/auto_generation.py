"""
byceps.services.tournament.qualifier_finals.auto_generation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Draw a stage with `auto_generate` as soon as all of its source stages
are completed.

This happens after the commit of the action that completed the last of
them (signal `stage_completed_committed`), under the exclusive lock of
the tournament, as a draw by hand does (see `auto_draw` of the
tournament service): the stage is drawn once, by whichever comes last,
and only as long as nothing has been drawn or played in it. What
refuses a draw by hand (e.g. a running check-in) refuses it as well.
The system draws, so the audit log names no actor.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.party.models import PartyID
from byceps.services.tournament.auto_draw import (
    AutoDraw,
    AutoDrawRules,
    draw_when_due,
    find_stages_fed_by,
    get_source_stage_ids,
    is_untouched,
)
from byceps.services.tournament.dbmodels import DbTournamentStage
from byceps.services.tournament.generation_guard import (
    check_generation_allowed,
)
from byceps.services.tournament.models import Match, StageID, TournamentID
from byceps.services.tournament.signals import stage_completed_committed
from byceps.services.tournament.stage_service import is_stage_fully_completed
from byceps.util.result import Result

from .settings import generates_automatically
from .start_times import get_round_starts_of_automatic_draw


@stage_completed_committed.connect
def _on_stage_completed_committed(
    sender,
    *,
    party_id: PartyID,
    tournament_id: TournamentID,
    stage_id: StageID,
    correlation_id: str | None,
) -> None:
    for target_stage_id in find_stages_fed_by(
        tournament_id, stage_id, _generates_automatically
    ):
        draw_when_due(
            AutoDraw(
                party_id=party_id,
                tournament_id=tournament_id,
                stage_id=target_stage_id,
                correlation_id=correlation_id,
                source_stage_id=stage_id,
            ),
            _RULES,
        )


def generate_if_sources_completed(
    party_id: PartyID,
    tournament_id: TournamentID,
    stage_id: StageID,
    correlation_id: str | None,
) -> Result[list[Match] | None, str]:
    """Draw the stage if it is due; return its matches, or `None` if it
    is not due (anymore). Commits or rolls back."""
    return draw_when_due(
        AutoDraw(
            party_id=party_id,
            tournament_id=tournament_id,
            stage_id=stage_id,
            correlation_id=correlation_id,
        ),
        _RULES,
    )


def _generates_automatically(db_stage: DbTournamentStage) -> bool:
    return generates_automatically(db_stage.settings_json)


def _is_due(db_stage: DbTournamentStage) -> bool:
    """Tell whether the stage still waits for its automatic draw and all
    of its source stages are completed."""
    source_stage_ids = get_source_stage_ids(db_stage)
    tournament_id = db_stage.tournament_id
    return (
        _generates_automatically(db_stage)
        and bool(source_stage_ids)
        and all(
            is_stage_fully_completed(tournament_id, source_stage_id)
            for source_stage_id in source_stage_ids
        )
        and is_untouched(db_stage)
    )


_RULES = AutoDrawRules(
    log_drawn='tournament.qualifier_finals_generated',
    log_refused='tournament.qualifier_finals_generation_failed',
    is_due=_is_due,
    get_round_starts=get_round_starts_of_automatic_draw,
    check=check_generation_allowed,
)
