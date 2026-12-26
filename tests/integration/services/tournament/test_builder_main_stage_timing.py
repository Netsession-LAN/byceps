"""
The first round of a main stage the stage builder generates
automatically starts now, rounded up to five minutes, but not
before the tournament starts and not before the preliminary is planned
to end.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

from freezegun import freeze_time
import pytest

from byceps.database import db
from byceps.services.tournament import (
    builder_auto_generation,
    match_queries,
    stage_builder_service,
    tournament_queries,
)
from byceps.services.tournament.dbmodels import DbTournamentStage
from byceps.services.tournament.models import (
    StageBuilderStructure,
    StageType,
)
from byceps.services.tournament.stage_builder_timing import StageTiming

from .service_test_helpers import (
    _create_solo_duel,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
)


TIMING = StageTiming(
    match_duration_minutes=30,
    max_matches_per_round=None,
    break_between_rounds_minutes=None,
)


@pytest.fixture
def make_planned(party, admin_user, make_user, make_ticket_category):
    """Return a factory: a tournament of the stage builder (groups before
    a single elimination of 8) with 12 players; return the tournament
    and its stages by role."""

    def _make(starts_at):
        tournament = _create_solo_duel(
            party.id,
            admin_user,
            'tournament-builder-timing-',
            'Builder Timing',
            participant_limit=64,
            starts_at=starts_at,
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
            TIMING,
            admin_user,
        ).is_ok()
        players = _make_users(make_user, 'BuilderTime_', 12)
        _register_with_tickets(
            party.id, tournament.id, players, make_ticket_category
        )
        stages = tournament_queries.get_stages_for_tournament(
            party.id, tournament.id
        )
        by_role = {
            stage.settings.get('builder_role'): stage for stage in stages
        }
        return tournament, by_role['preliminary'], by_role['main']

    return _make


def _first_round_start(main_stage):
    db_stage = db.session.get(DbTournamentStage, main_stage.id)
    starts = builder_auto_generation._get_round_starts_now(
        db_stage.tournament_id, db_stage
    )
    return starts[1]


@pytest.mark.parametrize(
    ('now', 'expected'),
    [
        ('2026-12-23 18:05:00', datetime(2026, 12, 23, 18, 5)),
        ('2026-12-23 18:05:01', datetime(2026, 12, 23, 18, 10)),
        ('2026-12-23 18:06:00', datetime(2026, 12, 23, 18, 10)),
    ],
)
def test_now_is_rounded_up_to_five_minutes(make_planned, now, expected):
    """At 18:05:00 the round starts at 18:05, not 18:10."""
    _, _, main_stage = make_planned(datetime(2026, 12, 23, 12, 0))

    with freeze_time(now):
        assert _first_round_start(main_stage) == expected


def test_not_before_the_preliminary_is_planned_to_end(
    party, admin_user, make_planned
):
    """The main stage got times before the preliminary."""
    starts_at = (datetime.utcnow() + timedelta(hours=2)).replace(
        second=0, microsecond=0
    )
    tournament, preliminary, main_stage = make_planned(starts_at)
    _publish(party.id, tournament.id, admin_user)
    _generate_matches(party.id, tournament.id, preliminary.id, admin_user)
    planned_end = max(
        match.scheduled_at
        for match in match_queries.get_matches_for_tournament(
            party.id, tournament.id
        )
        if match.scheduled_at is not None and match.stage_id != main_stage.id
    ) + timedelta(minutes=TIMING.match_duration_minutes)
    assert planned_end > starts_at

    assert _first_round_start(main_stage) == planned_end


def test_not_before_the_tournament_starts(make_planned):
    starts_at = (datetime.utcnow() + timedelta(hours=3)).replace(
        second=0, microsecond=0
    )
    _, _, main_stage = make_planned(starts_at)

    assert _first_round_start(main_stage) == starts_at
