"""
Settings that would fail later are refused or warned about early:
check-in times, a planner main stage below the participant limit,
FlatOut 2 next to another stage of the planner, groups that
cannot be formed and more qualifiers than participants.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament import (
    stage_builder_service,
    tournament_queries,
    tournament_service,
)
from byceps.services.tournament.blueprints.admin.routes_tournament_view import (
    _get_changeable_stage_ids,
)
from byceps.services.tournament.blueprints.admin.setup_warnings import (
    collect_setup_warnings,
)
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.ffa_stage_builder_validation import (
    validate_ffa_stage_builder_settings,
)
from byceps.services.tournament.models import (
    StageBuilderStructure,
    StageType,
)
from byceps.services.tournament.stage_builder_timing import StageTiming

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _field_values_of,
    _make_users,
    _publish,
    _register_with_tickets,
)


START = datetime(2027, 1, 2, 12, 0)
TIMING = StageTiming(
    match_duration_minutes=30,
    max_matches_per_round=None,
    break_between_rounds_minutes=None,
)


def _duel(party, admin_user, **fields):
    return _create_solo_duel(
        party.id, admin_user, 'setup-checks-', 'Setup Checks', **fields
    )


def _warnings(party, tournament):
    tournament = tournament_service.find_tournament_for_party(
        party.id, tournament.id
    )
    return collect_setup_warnings(
        tournament,
        tournament_queries.get_stages_for_tournament(party.id, tournament.id),
        tournament_queries.get_participants_for_tournament(
            party.id, tournament.id
        ),
        [],
    )


def _plan(party, tournament, admin_user, **structure):
    return stage_builder_service.build_stage_builder_plan(
        party.id,
        tournament.id,
        StageBuilderStructure(**structure),
        TIMING,
        admin_user,
    )


def test_reversed_checkin_times_are_refused(admin_app, party, admin_user):
    tournament = _duel(party, admin_user, starts_at=START)

    for open_at, close_at in [
        (START - timedelta(minutes=10), START - timedelta(minutes=30)),
        (START - timedelta(minutes=30), START - timedelta(minutes=30)),
        (START - timedelta(minutes=30), START + timedelta(minutes=5)),
    ]:
        result = tournament_service.update_tournament(
            party.id,
            tournament.id,
            admin_user,
            _field_values_of(
                tournament, checkin_open_at=open_at, checkin_close_at=close_at
            ),
        )
        assert result.is_err(), (open_at, close_at)


def test_fitting_checkin_times_are_saved(admin_app, party, admin_user):
    tournament = _duel(party, admin_user, starts_at=START)

    result = tournament_service.update_tournament(
        party.id,
        tournament.id,
        admin_user,
        _field_values_of(
            tournament,
            checkin_open_at=START - timedelta(minutes=30),
            checkin_close_at=START,
        ),
    )

    assert result.is_ok()


def test_stored_reversed_checkin_times_are_warned_about(
    admin_app, party, admin_user
):
    tournament = _duel(party, admin_user, starts_at=START)
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament.id)
        .values(
            checkin_open_at=START - timedelta(minutes=10),
            checkin_close_at=START - timedelta(minutes=30),
        )
    )
    db.session.commit()

    [warning] = _warnings(party, tournament)

    assert 'Check-in' in warning


def test_planner_refuses_a_limit_above_the_main_stage(
    admin_app, party, admin_user
):
    tournament = _duel(party, admin_user, participant_limit=16)

    result = _plan(
        party,
        tournament,
        admin_user,
        main_stage_type=StageType.single_elimination,
        main_stage_size=8,
    )

    assert result.is_err()
    assert 'Teilnehmerlimit' in result.unwrap_err()


def test_planner_takes_a_limit_that_fits(admin_app, party, admin_user):
    tournament = _duel(party, admin_user, participant_limit=8)

    result = _plan(
        party,
        tournament,
        admin_user,
        main_stage_type=StageType.single_elimination,
        main_stage_size=8,
    )

    assert result.is_ok()


def test_too_many_ready_for_the_main_stage_are_warned_about(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _duel(party, admin_user)
    assert _plan(
        party,
        tournament,
        admin_user,
        main_stage_type=StageType.single_elimination,
        main_stage_size=8,
    ).is_ok()
    players = _make_users(make_user, 'SetupM1_', 9)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )

    [warning] = _warnings(party, tournament)

    assert '9 Teilnehmer sind bereit' in warning


def test_planner_refuses_flatout2_next_to_another_stage(admin_app):
    for preliminary, main in [
        (StageType.ffa_simple, StageType.ffa_flatout2_single_elimination),
        (StageType.ffa_flatout2_single_elimination, StageType.ffa_simple),
    ]:
        result = validate_ffa_stage_builder_settings(
            StageBuilderStructure(
                main_stage_type=main,
                main_stage_size=16,
                preliminary_type=preliminary,
                max_players_per_match=8,
            )
        )
        assert result.is_err(), (preliminary, main)


def test_groups_that_cannot_be_formed_are_warned_about(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _duel(party, admin_user)
    assert _plan(
        party,
        tournament,
        admin_user,
        main_stage_type=StageType.single_elimination,
        main_stage_size=8,
        preliminary_type=StageType.round_robin_groups,
        round_robin_builder_mode='standard',
    ).is_ok()
    players = _make_users(make_user, 'SetupD14_', 9)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )

    [warning] = _warnings(party, tournament)

    assert 'Mit 9 bereiten Teilnehmern' in warning


def test_an_empty_stage_of_a_running_tournament_can_be_edited(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _duel(party, admin_user)
    stage = _create_stage(
        party.id, tournament.id, admin_user, StageType.swiss, 'Swiss'
    )
    players = _make_users(make_user, 'SetupEdit_', 4)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    tournament = tournament_service.find_tournament_for_party(
        party.id, tournament.id
    )
    stages = tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    )

    assert _get_changeable_stage_ids(tournament, stages) == {stage.id}


def test_more_qualifiers_than_participants_are_warned_about(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _duel(party, admin_user)
    source = _create_stage(
        party.id, tournament.id, admin_user, StageType.swiss, 'Swiss'
    )
    _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Final',
        settings={
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(source.id)],
            'qualifier_top_n': 8,
        },
    )
    players = _make_users(make_user, 'SetupM4_', 4)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )

    [warning] = _warnings(party, tournament)

    assert 'die besten 8' in warning
