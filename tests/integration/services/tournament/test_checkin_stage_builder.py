"""
The check-in of a tournament planned with the stage builder: the main
stage has its matches prepared from the start, waiting for the
qualifiers of the preliminary round; that is no draw, so the check-in
stays possible until the preliminary round is drawn.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament import (
    checkin_service,
    stage_builder_service,
    tournament_queries,
    tournament_service,
)
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.models import (
    RegistrationMode,
    StageBuilderStructure,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.stage_builder_timing import StageTiming
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token

from .service_test_helpers import (
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
)


GROUPS_BEFORE_SINGLE_ELIMINATION = StageBuilderStructure(
    main_stage_type=StageType.single_elimination,
    main_stage_size=8,
    preliminary_type=StageType.round_robin_groups,
    round_robin_builder_mode='standard',
)
FLATOUT2_BEFORE_FLATOUT2 = StageBuilderStructure(
    main_stage_type=StageType.ffa_flatout2_single_elimination,
    main_stage_size=8,
    max_players_per_match=8,
    preliminary_type=StageType.ffa_flatout2_single_elimination,
)
NO_TIMING = StageTiming(
    match_duration_minutes=None,
    max_matches_per_round=None,
    break_between_rounds_minutes=None,
)
DRAWN = 'Der Check-in ist vorbei: Die Matches sind ausgelost.'


def _planned_tournament(
    party,
    admin_user,
    players,
    make_ticket_category,
    structure=GROUPS_BEFORE_SINGLE_ELIMINATION,
):
    tournament = tournament_service.create_tournament(
        party.id,
        'tournament-checkin-plan-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Checkin Plan',
            mode=(
                TournamentMode.duel
                if structure is GROUPS_BEFORE_SINGLE_ELIMINATION
                else TournamentMode.ffa
            ),
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    stage_builder_service.build_stage_builder_plan(
        party.id,
        tournament.id,
        structure,
        NO_TIMING,
        admin_user,
    ).unwrap()
    return tournament


def _set_window(tournament, open_offset_hours, close_offset_hours):
    now = datetime.utcnow()
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament.id)
        .values(
            checkin_open_at=now + timedelta(hours=open_offset_hours),
            checkin_close_at=now + timedelta(hours=close_offset_hours),
        )
    )
    db.session.commit()


def _stage(party, tournament, role):
    return next(
        stage
        for stage in tournament_queries.get_stages_for_tournament(
            party.id, tournament.id
        )
        if stage.settings.get('builder_role') == role
    )


def test_players_check_in_until_the_preliminary_round_is_drawn(
    party, admin_user, make_user, make_ticket_category
):
    players = _make_users(make_user, 'NS_CheckinPlan_', 12)
    tournament = _planned_tournament(
        party, admin_user, players, make_ticket_category
    )
    _set_window(tournament, -1, 1)
    _publish(party.id, tournament.id, admin_user)

    for player in players:
        assert checkin_service.check_in(party.id, tournament.id, player).is_ok()

    _set_window(tournament, -2, -1)
    _generate_matches(
        party.id,
        tournament.id,
        _stage(party, tournament, 'preliminary').id,
        admin_user,
    )

    participant = tournament_queries.get_participants_for_tournament(
        party.id, tournament.id
    )[0]
    result = checkin_service.set_checkin_by_admin(
        party.id, tournament.id, participant.id, False, admin_user
    )
    assert result.unwrap_err() == DRAWN


def test_players_check_in_before_a_flatout2_preliminary_is_drawn(
    party, admin_user, make_user, make_ticket_category
):
    players = _make_users(make_user, 'NS_CheckinFo2_', 11)
    tournament = _planned_tournament(
        party,
        admin_user,
        players,
        make_ticket_category,
        FLATOUT2_BEFORE_FLATOUT2,
    )
    _set_window(tournament, -1, 1)
    _publish(party.id, tournament.id, admin_user)

    for player in players:
        assert checkin_service.check_in(party.id, tournament.id, player).is_ok()
