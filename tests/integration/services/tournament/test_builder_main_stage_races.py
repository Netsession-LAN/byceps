"""
The last matches of two preliminary groups of the stage builder,
completed at the same time: the main stage is drawn exactly once.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    result_service,
    stage_builder_service,
    tournament_queries,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentAuditLog,
    DbTournamentMatch,
)
from byceps.services.tournament.models import (
    StageBuilderStructure,
    StageType,
)

from .race_helpers import count_ok, errors, run_at_once_after
from .service_test_helpers import (
    _admin_report,
    _create_solo_duel,
    _generate_matches,
    _make_users,
    _matches_with_slots,
    _publish,
    _register_with_tickets,
    NO_STAGE_TIMING,
)

from tests.helpers import generate_token


def _make_groups(party, admin_user, make_user, make_ticket_category):
    """Two groups of six before a single elimination of eight; return
    the tournament and the main stage."""
    tournament = _create_solo_duel(
        party.id,
        admin_user,
        'tournament-builder-race-',
        'Builder Race',
        participant_limit=64,
    )
    assert stage_builder_service.build_stage_builder_plan(
        party.id,
        tournament.id,
        StageBuilderStructure(
            main_stage_type=StageType.single_elimination,
            main_stage_size=8,
            preliminary_type=StageType.round_robin_groups,
            round_robin_builder_mode='standard',
        ),
        NO_STAGE_TIMING,
        admin_user,
    ).is_ok()
    players = _make_users(make_user, 'BuilderRace_', 12)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    stages = tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    )
    by_role = {stage.settings.get('builder_role'): stage for stage in stages}
    _generate_matches(
        party.id, tournament.id, by_role['preliminary'].id, admin_user
    )
    _publish(party.id, tournament.id, admin_user)
    return tournament, by_role['main']


def _report(party, tournament, match, admin_user):
    return _admin_report(
        party.id,
        tournament.id,
        match,
        admin_user,
        1,
        'builder-race-' + generate_token(),
    )


def _open_matches_by_group(party, tournament, main_stage) -> dict:
    matches, _ = _matches_with_slots(party.id, tournament.id)
    by_group: dict = {}
    for match in matches:
        if match.stage_id != main_stage.id:
            by_group.setdefault(match.stage_id, [])
            if match.state.value != 'completed':
                by_group[match.stage_id].append(match)
    return by_group


def _leave_one_match_per_group(party, tournament, main_stage, admin_user):
    """Complete the groups up to one ready match each; return those."""
    for _ in range(100):
        by_group = _open_matches_by_group(party, tournament, main_stage)
        busy = [matches for matches in by_group.values() if len(matches) > 1]
        if not busy:
            return [matches[0] for matches in by_group.values()]
        match = next(m for m in busy[0] if m.state.value == 'ready')
        assert _report(party, tournament, match, admin_user).is_ok()

    raise AssertionError('The groups did not settle.')


def _main_stage_draws(main_stage) -> int:
    return len(
        db.session.scalars(
            select(DbTournamentAuditLog.id).filter_by(
                object_id=main_stage.id, action='matches_generated'
            )
        ).all()
    )


def test_two_groups_completed_at_the_same_time_draw_the_main_stage_once(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament, main_stage = _make_groups(
        party, admin_user, make_user, make_ticket_category
    )
    last_matches = _leave_one_match_per_group(
        party, tournament, main_stage, admin_user
    )
    assert len(last_matches) == 2
    assert all(match.state.value == 'ready' for match in last_matches)

    # Each call is held right after it has announced its completed
    # match and group, before its commit: both groups are completed,
    # but neither call has committed yet.
    outcomes = run_at_once_after(
        admin_app,
        [
            lambda match=match: _report(party, tournament, match, admin_user)
            for match in last_matches
        ],
        result_service,
        'announce_match_completion',
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    assert _main_stage_draws(main_stage) == 1
    main_match_count = len(
        db.session.scalars(
            select(DbTournamentMatch.id).filter_by(stage_id=main_stage.id)
        ).all()
    )
    assert main_match_count > 0
