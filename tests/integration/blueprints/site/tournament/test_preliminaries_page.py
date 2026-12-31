"""
The preliminaries page shows a preliminary round of the stage builder
before its draw – also while participants can still check in –
and also for Swiss and FFA; a round without a title is
named by its number, not "None".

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

from tests.helpers import generate_token, http_client
from tests.integration.services.tournament.service_test_helpers import (
    _create_stage,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
)


NO_TIMING = StageTiming(
    match_duration_minutes=None,
    max_matches_per_round=None,
    break_between_rounds_minutes=None,
)


def _plan(party, admin_user, players, mode, structure):
    tournament = tournament_service.create_tournament(
        party.id,
        'tournament-prelims-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Preliminaries',
            mode=mode,
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()
    _register_with_tickets(party.id, tournament.id, players, players.tickets)
    stage_builder_service.build_stage_builder_plan(
        party.id, tournament.id, structure, NO_TIMING, admin_user
    ).unwrap()
    return tournament


def _preliminary(party, tournament):
    return next(
        stage
        for stage in tournament_queries.get_stages_for_tournament(
            party.id, tournament.id
        )
        if stage.settings.get('builder_role') == 'preliminary'
    )


def _set_checkin_window(tournament, open_offset_hours, close_offset_hours):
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


def _page(site_app, tournament, page='preliminaries'):
    url = f'http://www.acmecon.test/tournaments/{tournament.slug}/{page}'
    with http_client(site_app) as client:
        return client.get(url)


def _shows_none(body) -> bool:
    return '>None<' in body.replace(' ', '').replace('\n', '')


class _Players(list):
    tickets = None


def _players(make_user, make_ticket_category, count):
    players = _Players(_make_users(make_user, 'NS_Prelims_', count))
    players.tickets = make_ticket_category
    return players


def test_planned_groups_are_shown_before_the_draw(
    site_app, party, admin_user, make_user, make_ticket_category
):
    players = _players(make_user, make_ticket_category, 12)
    tournament = _plan(
        party,
        admin_user,
        players,
        TournamentMode.duel,
        StageBuilderStructure(
            main_stage_type=StageType.single_elimination,
            main_stage_size=8,
            preliminary_type=StageType.round_robin_groups,
            round_robin_builder_mode='standard',
        ),
    )

    response = _page(site_app, tournament)

    assert response.status_code == 200
    assert 'Die Einteilung der Vorrunde steht fest' in response.get_data(
        as_text=True
    )


GROUPS_BEFORE_SINGLE_ELIMINATION = StageBuilderStructure(
    main_stage_type=StageType.single_elimination,
    main_stage_size=8,
    preliminary_type=StageType.round_robin_groups,
    round_robin_builder_mode='standard',
)


def test_planned_groups_are_shown_while_participants_can_check_in(
    site_app, party, admin_user, make_user, make_ticket_category
):
    players = _players(make_user, make_ticket_category, 12)
    tournament = _plan(
        party,
        admin_user,
        players,
        TournamentMode.duel,
        GROUPS_BEFORE_SINGLE_ELIMINATION,
    )
    _publish(party.id, tournament.id, admin_user)

    status_codes = []
    for open_offset, close_offset in [(1, 2), (-1, 1)]:  # before, open
        _set_checkin_window(tournament, open_offset, close_offset)
        status_codes.append(_page(site_app, tournament).status_code)

    assert status_codes == [200, 200]


def test_no_preliminary_is_shown_when_too_few_have_checked_in(
    site_app, party, admin_user, make_user, make_ticket_category
):
    players = _players(make_user, make_ticket_category, 12)
    tournament = _plan(
        party,
        admin_user,
        players,
        TournamentMode.duel,
        GROUPS_BEFORE_SINGLE_ELIMINATION,
    )
    _publish(party.id, tournament.id, admin_user)
    _set_checkin_window(tournament, -2, -1)  # over, nobody checked in

    response = _page(site_app, tournament)

    assert response.status_code == 302


def test_a_drawn_swiss_preliminary_is_shown(
    site_app, party, admin_user, make_user, make_ticket_category
):
    players = _players(make_user, make_ticket_category, 12)
    tournament = _plan(
        party,
        admin_user,
        players,
        TournamentMode.duel,
        StageBuilderStructure(
            main_stage_type=StageType.single_elimination,
            main_stage_size=8,
            preliminary_type=StageType.swiss,
            swiss_threshold=3,
        ),
    )
    _publish(party.id, tournament.id, admin_user)
    preliminary = _preliminary(party, tournament)
    _generate_matches(party.id, tournament.id, preliminary.id, admin_user)

    response = _page(site_app, tournament)

    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert players[0].screen_name in body
    assert not _shows_none(body)


def test_an_ffa_preliminary_is_shown(
    site_app, party, admin_user, make_user, make_ticket_category
):
    players = _players(make_user, make_ticket_category, 10)
    tournament = _plan(
        party,
        admin_user,
        players,
        TournamentMode.ffa,
        StageBuilderStructure(
            main_stage_type=StageType.ffa_single_elimination,
            main_stage_size=8,
            max_players_per_match=4,
            preliminary_type=StageType.ffa_single_elimination,
        ),
    )

    response = _page(site_app, tournament)

    assert response.status_code == 200


def test_rounds_without_a_title_are_named_by_number(
    site_app, party, admin_user, make_user, make_ticket_category
):
    players = _players(make_user, make_ticket_category, 4)
    tournament = tournament_service.create_tournament(
        party.id,
        'tournament-untitled-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Untitled Rounds',
            mode=TournamentMode.ffa,
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()
    stage = _create_stage(
        party.id, tournament.id, admin_user, StageType.ffa_simple, 'FFA'
    )
    _register_with_tickets(party.id, tournament.id, players, players.tickets)
    _publish(party.id, tournament.id, admin_user)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    pages = [
        _page(site_app, tournament, page) for page in ['matches', 'bracket']
    ]

    assert [_shows_none(page.get_data(as_text=True)) for page in pages] == [
        False,
        False,
    ]
