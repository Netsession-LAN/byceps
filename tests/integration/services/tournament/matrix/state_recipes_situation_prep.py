"""
Preparations of the table "tournament situation × action" (state tables):
the building blocks a recipe uses to bring a tournament into the
variant of its cell – a stage, generated matches, a result, a check-in
window or a roster lock.

Services do the work where one exists. Times are written directly, as
`state_world.py` does; so is the check-in window around a generation
in a situation whose window has not ended (generating there is refused,
the matches would not exist otherwise).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    match_generation,
    match_queries,
    participant_admin_service,
    stage_service,
    tournament_queries,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentParticipant,
    DbTournamentStage,
)
from byceps.services.tournament.models import StageType
from byceps.services.tournament.result_report_mode import (
    RESULT_REPORT_MODE_BOTH_MUST_CONFIRM,
)
from byceps.services.tournament.stage_activation import (
    delete_all_stages_for_tournament,
)

from .state_recipes_situation import Context
from .state_world import (
    ENDED,
    as_draft,
    enter_admin_result,
    write_fields,
    write_times,
)


PLAYED_SITUATIONS = frozenset(
    {'live_playing', 'live_all_matches_done', 'canceled', 'closed'}
)
REPORT_SETTINGS = {'result_report_mode': RESULT_REPORT_MODE_BOTH_MUST_CONFIRM}


# --- reading ------------------------------------------------------------------


def tournament_row(tournament) -> DbTournament | None:
    db.session.expire_all()
    return db.session.get(DbTournament, tournament.id)


def participant_row(participant_id) -> DbTournamentParticipant | None:
    db.session.expire_all()
    return db.session.get(DbTournamentParticipant, participant_id)


def participant_of_user(tournament, user) -> DbTournamentParticipant | None:
    db.session.expire_all()
    return db.session.scalar(
        select(DbTournamentParticipant).filter_by(
            tournament_id=tournament.id, user_id=user.id
        )
    )


def stages(ctx: Context, tournament) -> list:
    db.session.expire_all()
    return tournament_queries.get_stages_for_tournament(
        ctx.party.id, tournament.id
    )


def matches(ctx: Context, tournament, stage=None) -> list:
    db.session.expire_all()
    found = match_queries.get_matches_for_tournament(
        ctx.party.id, tournament.id
    )
    if stage is not None:
        found = [match for match in found if match.stage_id == stage.id]
    return sorted(found, key=lambda m: (m.round_no, m.match_no))


def slots_of(match) -> list:
    db.session.expire_all()
    slots = match_queries.get_match_slots({match.id}).get(match.id, [])
    return sorted(slots, key=lambda slot: slot.slot_no)


def match_with(ctx: Context, tournament, participant_id):
    for match in matches(ctx, tournament):
        if participant_id in {s.participant_id for s in slots_of(match)}:
            return match
    raise AssertionError('participant has no match')


# --- stages and matches --------------------------------------------------------


def add_stage(
    ctx: Context,
    tournament,
    stage_type=StageType.single_elimination,
    *,
    settings: dict | None = None,
):
    with as_draft(tournament):
        return stage_service.create_stage(
            ctx.party.id,
            tournament.id,
            stage_service.StageDetails(
                type=stage_type,
                name='Prepared',
                settings=REPORT_SETTINGS | (settings or {}),
            ),
            ctx.admin,
        ).unwrap()


def write_stage_settings(stage, **settings) -> None:
    """Merge settings into a stage directly (no service checks)."""
    db_stage = db.session.get(DbTournamentStage, stage.id)
    db_stage.settings_json = {**(db_stage.settings_json or {}), **settings}
    db.session.commit()


def add_source_stage(ctx: Context, tournament):
    """A group stage, whose best a single elimination stage may take
    (a pair the core allows)."""
    return add_stage(ctx, tournament, StageType.round_robin_groups)


def ensure_stage(ctx: Context, tournament):
    existing = stages(ctx, tournament)
    return existing[0] if existing else add_stage(ctx, tournament)


def drop_stages(tournament) -> None:
    """Delete the stages with their matches (the service the mode change
    uses)."""
    delete_all_stages_for_tournament(tournament.id)
    db.session.commit()


def generate(ctx: Context, tournament, stage) -> None:
    """Generate the stage's matches; a check-in window that has not
    ended is lifted for the generation (written directly)."""
    row = tournament_row(tournament)
    window = (row.checkin_open_at, row.checkin_close_at)
    if any(window):
        write_fields(tournament, checkin_open_at=None, checkin_close_at=None)
    match_generation.generate_stage_matches(
        ctx.party.id, tournament.id, stage.id, ctx.admin
    ).unwrap()
    if any(window):
        write_fields(
            tournament, checkin_open_at=window[0], checkin_close_at=window[1]
        )


def ensure_matches(ctx: Context, tournament) -> list:
    stage = ensure_stage(ctx, tournament)
    if not matches(ctx, tournament, stage):
        generate(ctx, tournament, stage)
    return matches(ctx, tournament, stage)


def solo_match(ctx: Context):
    ensure_matches(ctx, ctx.world.solo)
    return match_with(ctx, ctx.world.solo, ctx.world.participant_ids['S'])


def enter_result(ctx: Context, tournament, match) -> None:
    enter_admin_result(ctx.party, tournament, match, ctx.admin)


def remove_participant(ctx: Context, tournament, participant_id) -> None:
    with as_draft(tournament, only=ENDED):
        participant_admin_service.remove_participant_by_admin(
            ctx.party.id,
            tournament.id,
            participant_id,
            ctx.admin,
            comment='Prepared for the cell',
        ).unwrap()


# --- times, written directly ----------------------------------------------------


def checkin_window(ctx: Context, tournament) -> None:
    """Give the tournament a check-in window if it has none: ahead in a
    draft, over in a played situation."""
    row = tournament_row(tournament)
    if row.checkin_open_at is not None:
        return
    if ctx.base in PLAYED_SITUATIONS:
        write_times(tournament, checkin_open_at=-3, checkin_close_at=-2.5)
    else:
        write_times(tournament, checkin_open_at=3.2, checkin_close_at=3.6)


def registration_window(ctx: Context, tournament) -> None:
    """In a draft with an open check-in window, registration is still
    open (deadline and roster lock ahead, before the window ends)."""
    if ctx.base == 'draft_checkin_open':
        write_times(tournament, registration_deadline=0.5, roster_lock_at=0.5)


def roster_lock_ahead(ctx: Context, tournament) -> None:
    if ctx.base == 'draft_checkin_open':
        registration_window(ctx, tournament)
    else:
        write_times(tournament, roster_lock_at=3)


def roster_lock_passed(tournament) -> None:
    write_times(tournament, roster_lock_at=-0.5)
