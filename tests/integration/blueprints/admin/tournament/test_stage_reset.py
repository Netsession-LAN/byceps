"""
Admin: reset a stage – delete its matches with their results so it
can be generated anew.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    stage_service,
    tournament_lifecycle_service,
    tournament_queries,
)
from byceps.services.tournament.dbmodels import DbTournamentAuditLog
from byceps.services.tournament.models import StageType

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    generate,
    get_matches,
    pop_flashes,
    publish,
    report_all_open_duel_matches,
    report_open_duel_matches,
    tournament_path,
)


# shared fixtures
_no_stale_flashes = stage_fixtures._no_stale_flashes
add_players = stage_fixtures.add_players
make_tournament = stage_fixtures.make_tournament
manager = stage_fixtures.manager
manager_client = stage_fixtures.manager_client
ticket_category = stage_fixtures.ticket_category
tourney_app = stage_fixtures.tourney_app
viewer_client = stage_fixtures.viewer_client


CLOSED_TOURNAMENT_ERROR = (
    'Abgeschlossene oder abgesagte Turniere lassen sich nicht zurücksetzen.'
)
FOLLOWING_STAGE_ERROR = (
    'Aus dieser Phase wurde schon eine Folgephase ausgelost. '
    'Setze zuerst diese Folgephase zurück.'
)


def _create_stage(tournament, manager, stage_type, name, settings=None):
    return stage_service.create_stage(
        tournament.party_id,
        tournament.id,
        stage_service.StageDetails(
            type=stage_type, name=name, settings=settings or {}
        ),
        manager,
    ).unwrap()


def _reset(client, tournament, stage):
    return client.post(f'{tournament_path(tournament)}/stages/{stage.id}/reset')


def _seeds(tournament):
    participants = tournament_queries.get_participants_for_tournament(
        tournament.party_id, tournament.id
    )
    return {participant.seed for participant in participants}


def _generated_knockout(manager_client, make_tournament, add_players, manager):
    tournament = make_tournament()
    add_players(tournament, 4)
    stage = _create_stage(
        tournament, manager, StageType.single_elimination, 'KO'
    )
    publish(tournament, manager)
    assert generate(manager_client, tournament, stage).status_code == 302
    pop_flashes(manager_client)
    return tournament, stage


def test_reset_deletes_results_and_seeds(
    manager_client, make_tournament, add_players, manager
):
    tournament, stage = _generated_knockout(
        manager_client, make_tournament, add_players, manager
    )
    assert report_open_duel_matches(manager_client, tournament) > 0
    view = manager_client.get(f'{tournament_path(tournament)}?tab=stages')
    assert f'/stages/{stage.id}/reset' in view.get_data(as_text=True)

    response = _reset(manager_client, tournament, stage)

    assert response.status_code == 302
    assert f'stage_id={stage.id}' in response.headers['Location']
    assert pop_flashes(manager_client) == ['Phase wurde zurückgesetzt.']
    assert get_matches(tournament, stage) == []
    assert _seeds(tournament) == {None}
    audit_entry = db.session.scalars(
        select(DbTournamentAuditLog).filter_by(
            object_id=stage.id, action='stage_reset'
        )
    ).one()
    assert audit_entry.actor_user_id == manager.id
    assert audit_entry.payload_json['match_count'] == 4
    # The stage can be generated again.
    assert generate(manager_client, tournament, stage).status_code == 302
    pop_flashes(manager_client)
    assert len(get_matches(tournament, stage)) == 4


def test_reset_requires_manage_permission(
    viewer_client, manager_client, make_tournament, add_players, manager
):
    tournament, stage = _generated_knockout(
        manager_client, make_tournament, add_players, manager
    )

    assert _reset(viewer_client, tournament, stage).status_code == 403
    assert len(get_matches(tournament, stage)) == 4


def test_reset_of_stage_without_matches(
    manager_client, make_tournament, manager
):
    tournament = make_tournament()
    stage = _create_stage(
        tournament, manager, StageType.single_elimination, 'KO'
    )

    _reset(manager_client, tournament, stage)

    assert pop_flashes(manager_client) == [
        'Diese Phase hat keine Matches, die zurückgesetzt werden können.'
    ]


def test_reset_blocked_for_canceled_tournament(
    manager_client, make_tournament, add_players, manager
):
    tournament, stage = _generated_knockout(
        manager_client, make_tournament, add_players, manager
    )
    tournament_lifecycle_service.cancel_tournament(
        tournament.party_id, tournament.id, manager
    ).unwrap()

    _reset(manager_client, tournament, stage)

    assert pop_flashes(manager_client) == [
        'Abgeschlossene oder abgesagte Turniere lassen sich nicht zurücksetzen.'
    ]
    assert len(get_matches(tournament, stage)) == 4


def test_reset_blocked_once_following_stage_is_generated(
    manager_client, make_tournament, add_players, manager
):
    tournament = make_tournament()
    add_players(tournament, 4)
    groups = _create_stage(
        tournament, manager, StageType.round_robin_groups, 'Gruppen'
    )
    final = _create_stage(
        tournament,
        manager,
        StageType.single_elimination,
        'Finale',
        {
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(groups.id)],
            'qualifier_top_n': 2,
        },
    )
    publish(tournament, manager)
    generate(manager_client, tournament, groups)
    report_all_open_duel_matches(manager_client, tournament)
    generate(manager_client, tournament, final)
    pop_flashes(manager_client)

    _reset(manager_client, tournament, groups)

    assert pop_flashes(manager_client) == [FOLLOWING_STAGE_ERROR]
    assert get_matches(tournament, groups)

    _reset(manager_client, tournament, final)
    assert pop_flashes(manager_client) == ['Phase wurde zurückgesetzt.']
    # A stage fed by qualifiers keeps the seeds.
    assert _seeds(tournament) == {1, 2, 3, 4}
    _reset(manager_client, tournament, groups)
    assert pop_flashes(manager_client) == ['Phase wurde zurückgesetzt.']
    assert _seeds(tournament) == {None}


def test_reset_of_builder_group_keeps_seeds(
    manager_client, make_tournament, add_players, manager
):
    """The seeds belong to the whole preliminary round, not to the one
    group that is reset."""
    tournament = make_tournament()
    participants = add_players(tournament, 4)
    group = _create_stage(
        tournament,
        manager,
        StageType.round_robin_groups,
        'Gruppe A',
        {
            'participant_source_mode': 'builder_fixed_participants',
            'builder_fixed_participant_ids': [
                str(participant.id) for participant in participants
            ],
        },
    )
    _create_stage(
        tournament,
        manager,
        StageType.single_elimination,
        'Hauptrunde',
        {
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(group.id)],
            'qualifier_top_n': 2,
        },
    )
    publish(tournament, manager)
    assert generate(manager_client, tournament, group).status_code == 302
    pop_flashes(manager_client)
    assert _seeds(tournament) == {1, 2, 3, 4}

    _reset(manager_client, tournament, group)

    assert pop_flashes(manager_client) == ['Phase wurde zurückgesetzt.']
    assert get_matches(tournament, group) == []
    assert _seeds(tournament) == {1, 2, 3, 4}
