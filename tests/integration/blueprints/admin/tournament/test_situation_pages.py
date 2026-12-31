"""
Admin: the forms of actions the tournament's situation does not allow
redirect with the reason; a refused generation leaves the seeds of the
form unset.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import select

from byceps.database import db
from byceps.services.ticketing import (
    ticket_creation_service,
    ticket_user_management_service,
)
from byceps.services.tournament import (
    generation_participants,
    match_generation,
    participant_admin_service,
    result_service,
    stage_service,
    team_captain_service,
    team_invite_service,
    tournament_lifecycle_service as lifecycle,
    tournament_queries,
)
from byceps.services.tournament.dbmodels import DbTournamentParticipant
from byceps.services.tournament.models import (
    ParticipantStatus,
    RegistrationMode,
    StageType,
)

from tests.helpers import generate_token
from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    get_matches,
    page_text,
    pop_flashes,
    publish,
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


OVER = 'Abgeschlossene oder abgesagte Turniere lassen sich nicht ändern.'
ONLY_IN_DRAFT = 'Phasen lassen sich nur im Entwurf ändern.'
BUILD_ONLY_IN_DRAFT = 'Die Phasenstruktur kann nur im Entwurf aufgebaut werden.'


def _create_stage(tournament, manager, name='KO'):
    return stage_service.create_stage(
        tournament.party_id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination, name=name, settings={}
        ),
        manager,
    ).unwrap()


@pytest.fixture
def make_ready(make_tournament, add_players, manager):
    """Return a factory for a draft tournament that can be published: a
    stage and two players."""

    def _make_ready():
        tournament = make_tournament()
        stage = _create_stage(tournament, manager)
        add_players(tournament, 2)
        return tournament, stage

    return _make_ready


def _end(tournament, manager, how):
    if how == 'closed':
        publish(tournament, manager)
        _play(tournament, manager)
        lifecycle.close_tournament(
            tournament.party_id, tournament.id, manager
        ).unwrap()
    else:
        lifecycle.cancel_tournament(
            tournament.party_id, tournament.id, manager
        ).unwrap()


def _play(tournament, manager):
    """Draw the stage and decide its match: only a tournament something
    has been played in can be completed."""
    (stage,) = tournament_queries.get_stages_for_tournament(
        tournament.party_id, tournament.id
    )
    (match,) = match_generation.generate_stage_matches(
        tournament.party_id, tournament.id, stage.id, manager
    ).unwrap()
    result_service.report_result(
        tournament.party_id,
        tournament.id,
        match.id,
        result_service.ResultSubmission(
            actor_user_id=manager.id,
            idempotency_key=generate_token(),
            winner_slot=1,
            score={'display': '1:0'},
            actor_is_admin_or_referee=True,
            admin_comment='Decided.',
        ),
    ).unwrap()


def _assert_redirected_with(client, response, message):
    assert response.status_code == 302
    assert pop_flashes(client) == [message]


@pytest.mark.parametrize('how', ['closed', 'canceled'])
def test_settings_form_of_an_ended_tournament(
    manager_client, make_ready, manager, how
):
    tournament, _ = make_ready()
    _end(tournament, manager, how)

    response = manager_client.post(
        f'{tournament_path(tournament)}/settings/general'
    )

    _assert_redirected_with(manager_client, response, OVER)


def test_prize_form_of_a_canceled_tournament(
    manager_client, make_ready, manager
):
    tournament, _ = make_ready()
    _end(tournament, manager, 'canceled')

    response = manager_client.get(
        f'{tournament_path(tournament)}/prizes/create'
    )

    _assert_redirected_with(manager_client, response, OVER)


def test_prize_form_of_a_closed_tournament(manager_client, make_ready, manager):
    """Prizes are still kept after the end."""
    tournament, _ = make_ready()
    _end(tournament, manager, 'closed')

    response = manager_client.get(
        f'{tournament_path(tournament)}/prizes/create'
    )

    assert response.status_code == 200


def test_stage_forms_of_a_running_tournament(
    manager_client, make_tournament, add_players, manager
):
    """A stage is added in draft only; an empty one is changed while
    the tournament runs, a drawn one is not."""
    tournament = make_tournament()
    drawn = _create_stage(tournament, manager, 'Drawn')
    empty = _create_stage(tournament, manager, 'Empty')
    add_players(tournament, 4)
    publish(tournament, manager)
    assert match_generation.generate_stage_matches(
        tournament.party_id, tournament.id, drawn.id, manager
    ).is_ok()
    stages_path = f'{tournament_path(tournament)}/stages'

    create = manager_client.get(f'{stages_path}/create')
    _assert_redirected_with(manager_client, create, ONLY_IN_DRAFT)

    drawn_update = manager_client.get(f'{stages_path}/{drawn.id}/update')
    _assert_redirected_with(manager_client, drawn_update, ONLY_IN_DRAFT)

    empty_update = manager_client.get(f'{stages_path}/{empty.id}/update')
    assert empty_update.status_code == 200


@pytest.mark.parametrize('how', ['closed', 'canceled'])
def test_stage_forms_of_an_ended_tournament(
    manager_client, make_ready, manager, how
):
    tournament, stage = make_ready()
    _end(tournament, manager, how)
    stages_path = f'{tournament_path(tournament)}/stages'

    update = manager_client.get(f'{stages_path}/{stage.id}/update')
    _assert_redirected_with(manager_client, update, OVER)


def test_structure_out_of_draft(manager_client, make_ready, manager):
    tournament, _ = make_ready()
    publish(tournament, manager)

    response = manager_client.post(
        f'{tournament_path(tournament)}/structure',
        data={
            'template': 'single_elimination',
            'single_elimination-main_stage_size': '8',
        },
    )

    _assert_redirected_with(manager_client, response, BUILD_ONLY_IN_DRAFT)


def test_structure_of_a_canceled_tournament(
    manager_client, make_tournament, manager
):
    """After the end, the refusal names the end, not the draft."""
    tournament = make_tournament()
    lifecycle.cancel_tournament(
        tournament.party_id, tournament.id, manager
    ).unwrap()

    response = manager_client.post(
        f'{tournament_path(tournament)}/structure',
        data={
            'template': 'single_elimination',
            'single_elimination-main_stage_size': '8',
        },
    )

    _assert_redirected_with(manager_client, response, OVER)
    assert (
        tournament_queries.get_stages_for_tournament(
            tournament.party_id, tournament.id
        )
        == []
    )


def _ticket_holder(make_user, ticket_category):
    user = make_user('U_' + generate_token())
    ticket = ticket_creation_service.create_ticket(ticket_category, user)
    ticket_user_management_service.appoint_user(ticket.id, user, user).unwrap()
    return user


def _make_team(tournament, name, members):
    captain, *mates = members
    team = team_captain_service.create_team_for_captain(
        tournament.party_id, tournament.id, captain, name
    ).unwrap()
    invite_code = db.session.scalar(
        select(DbTournamentParticipant.invite_code).filter_by(id=team.id)
    )
    for mate in mates:
        team_invite_service.join_team_by_invite_code(
            tournament.party_id, tournament.id, invite_code, mate
        ).unwrap()
    return team


def _seeds(tournament) -> dict:
    db.session.expire_all()
    return dict(
        db.session.execute(
            select(
                DbTournamentParticipant.id, DbTournamentParticipant.seed
            ).filter_by(tournament_id=tournament.id)
        ).all()
    )


def test_a_refused_generation_sets_no_seeds(
    manager_client, make_tournament, make_user, ticket_category, manager
):
    """A team without the required size refuses the drawing
    after the seeds of the form have been checked; they stay unset."""
    tournament = make_tournament(
        registration_mode=RegistrationMode.team,
        team_size=2,
        substitute_count=0,
    )
    stage = _create_stage(tournament, manager)
    users = [_ticket_holder(make_user, ticket_category) for _ in range(5)]
    teams = [
        _make_team(tournament, 'Full A', users[0:2]),
        _make_team(tournament, 'Full B', users[2:4]),
        _make_team(tournament, 'Short', users[4:5]),
    ]
    for team in teams:
        participant_admin_service.set_participant_status(
            tournament.party_id,
            tournament.id,
            team.id,
            ParticipantStatus.ready,
            manager,
        ).unwrap()
    seeds_before = _seeds(tournament)
    url = f'{tournament_path(tournament)}/stages/{stage.id}/generate'

    offered = generation_participants.get_stage_generation_participants(
        tournament.party_id, tournament.id, stage.id
    ).unwrap()

    response = manager_client.post(
        url, data={'auto_seed_participant_ids': [str(p.id) for p in offered]}
    )

    assert response.status_code == 302
    flashes = pop_flashes(manager_client)
    assert len(flashes) == 1
    assert flashes[0].startswith('Diese Teams haben nicht die nötige Größe')
    assert get_matches(tournament, stage) == []
    assert _seeds(tournament) == seeds_before


def test_settings_form_of_a_draft_tournament(manager_client, make_tournament):
    """The settings of a draft tournament are shown as forms."""
    tournament = make_tournament()

    response = manager_client.get(f'{tournament_path(tournament)}?tab=settings')

    assert response.status_code == 200
    assert 'Stage Cup' in page_text(response)
