"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import select, update

from byceps.database import db
from byceps.services.tournament import (
    registration_service,
    team_admin_service,
    team_captain_service,
    team_invite_service,
    tournament_queries,
    tournament_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import (
    CoinChargeMode,
    ParticipantStatus,
    RegistrationMode,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from .service_test_helpers import (
    _assign_party_ticket_to_user,
    _coins,
    _create_solo_duel,
    _give_tickets,
    _make_coin_team_tournament,
)

from tests.helpers import generate_token


def test_registration_limit_and_deregistration(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    challenger = make_user('NS_Limit_A_' + generate_token())
    reserve = make_user('NS_Limit_B_' + generate_token())

    tournament = _create_solo_duel(
        party.id,
        admin_user,
        'tournament-limit-',
        'NS Limit Demo',
        participant_limit=2,
    )

    _give_tickets(party.id, [user, challenger, reserve], make_ticket_category)

    assert registration_service.register_user(
        party.id, tournament.id, user
    ).is_ok()
    assert registration_service.register_user(
        party.id, tournament.id, challenger
    ).is_ok()
    assert registration_service.register_user(
        party.id, tournament.id, reserve
    ).is_err()

    assert registration_service.deregister_user(
        party.id, tournament.id, user
    ).is_ok()
    assert registration_service.register_user(
        party.id, tournament.id, reserve
    ).is_ok()

    visible_participants = tournament_queries.get_participants_for_tournament(
        party.id, tournament.id
    )
    assert all(
        participant.user_id != user.id for participant in visible_participants
    )

    all_participants = tournament_queries.get_participants_for_tournament(
        party.id, tournament.id, include_dropped=True
    )
    dropped_participant = next(
        participant
        for participant in all_participants
        if participant.user_id == user.id
    )
    assert dropped_participant.status == ParticipantStatus.dropped


def test_join_team_respects_team_size(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    teammate = make_user('NS_TeamMate_' + generate_token())
    extra_member = make_user('NS_Extra_' + generate_token())

    create_result = tournament_service.create_tournament(
        party.id,
        'tournament-team-size-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Team Size Demo',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.team_captain_managed,
            team_size=2,
            substitute_count=0,
        ),
    )
    assert create_result.is_ok()
    tournament = create_result.unwrap()

    _assign_party_ticket_to_user(party.id, user, make_ticket_category)
    _assign_party_ticket_to_user(party.id, teammate, make_ticket_category)
    _assign_party_ticket_to_user(party.id, extra_member, make_ticket_category)

    team_result = team_captain_service.create_team_for_captain(
        party.id, tournament.id, user, 'Team Alpha'
    )
    assert team_result.is_ok()
    participant = team_result.unwrap()

    invite_code = db.session.scalar(
        select(DbTournamentParticipant.invite_code).filter_by(id=participant.id)
    )
    assert invite_code

    assert team_invite_service.join_team_by_invite_code(
        party.id, tournament.id, invite_code, teammate
    ).is_ok()

    join_extra_result = team_invite_service.join_team_by_invite_code(
        party.id, tournament.id, invite_code, extra_member
    )
    assert join_extra_result.is_err()
    assert 'bereits voll' in join_extra_result.unwrap_err().lower()


def test_user_registration_requires_ticket_for_party(
    admin_app, party, admin_user, make_user
):
    user_without_ticket = make_user('NS_NoTicket_' + generate_token())

    create_result = tournament_service.create_tournament(
        party.id,
        'tournament-ticket-required-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Ticket Required',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    )
    assert create_result.is_ok()
    tournament = create_result.unwrap()

    register_without_ticket_result = registration_service.register_user(
        party.id,
        tournament.id,
        user_without_ticket,
    )
    assert register_without_ticket_result.is_err()
    assert (
        'ticket für diese party'
        in register_without_ticket_result.unwrap_err().lower()
    )


def test_user_registration_works_with_ticket_for_party(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    user_with_ticket = make_user('NS_WithTicket_' + generate_token())

    create_result = tournament_service.create_tournament(
        party.id,
        'tournament-ticket-allowed-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Ticket Allowed',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    )
    assert create_result.is_ok()
    tournament = create_result.unwrap()

    _assign_party_ticket_to_user(
        party.id, user_with_ticket, make_ticket_category
    )

    register_result = registration_service.register_user(
        party.id,
        tournament.id,
        user_with_ticket,
    )
    assert register_result.is_ok()


def test_team_only_tournament_blocks_solo_register_route(
    admin_app, party, admin_user, user, make_ticket_category
):
    create_result = tournament_service.create_tournament(
        party.id,
        'tournament-team-only-register-block-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Team Only Register Block',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.team_captain_managed,
            team_size=5,
            substitute_count=0,
        ),
    )
    assert create_result.is_ok()
    tournament = create_result.unwrap()

    _assign_party_ticket_to_user(party.id, user, make_ticket_category)

    register_result = registration_service.register_user(
        party.id,
        tournament.id,
        user,
    )
    assert register_result.is_err()
    assert 'team-anmeldung' in register_result.unwrap_err().lower()


def test_refund_after_captain_change_goes_to_former_captain(
    admin_app, isolated_party, admin_user, make_user, make_ticket_category
):
    party = isolated_party
    tournament, team, captain, mate = _make_coin_team_tournament(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        CoinChargeMode.captain_only,
    )
    assert (_coins(party, captain), _coins(party, mate)) == (7, 10)

    assert team_admin_service.assign_team_captain_by_admin(
        party.id, tournament.id, team.id, mate.id, admin_user
    ).is_ok()
    assert registration_service.deregister_user(
        party.id, tournament.id, mate
    ).is_ok()

    # The former captain paid and gets the coins back; nobody else gains.
    assert (_coins(party, captain), _coins(party, mate)) == (10, 10)


def test_removed_member_gets_coins_back_and_team_is_no_longer_ready(
    admin_app, isolated_party, admin_user, make_user, make_ticket_category
):
    party = isolated_party
    tournament, team, captain, mate = _make_coin_team_tournament(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        CoinChargeMode.all_members,
    )
    assert team_captain_service.set_managed_team_ready_state(
        party.id, tournament.id, team.id, captain, ready=True
    ).is_ok()
    assert _coins(party, mate) == 7

    assert team_admin_service.remove_team_member_by_admin(
        party.id, tournament.id, team.id, mate.id, admin_user
    ).is_ok()

    assert _coins(party, mate) == 10
    status = db.session.scalar(
        select(DbTournamentParticipant.status).filter_by(id=team.id)
    )
    assert status == ParticipantStatus.forming.value


def test_team_is_no_longer_ready_when_a_member_leaves(
    admin_app, isolated_party, admin_user, make_user, make_ticket_category
):
    party = isolated_party
    tournament, team, captain, mate = _make_coin_team_tournament(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        CoinChargeMode.captain_only,
    )
    assert team_captain_service.set_managed_team_ready_state(
        party.id, tournament.id, team.id, captain, ready=True
    ).is_ok()

    assert registration_service.deregister_user(
        party.id, tournament.id, mate
    ).is_ok()

    status = db.session.scalar(
        select(DbTournamentParticipant.status).filter_by(id=team.id)
    )
    assert status == ParticipantStatus.forming.value


def test_join_team_without_team_size_limit(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    """Teams of a tournament without a team size (e.g. old data) can be
    joined; this used to fail with an UnboundLocalError."""
    teammate = make_user('NS_NoLimit_' + generate_token())
    tournament = tournament_service.create_tournament(
        party.id,
        'tournament-no-limit-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS No Limit',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.team_captain_managed,
            team_size=2,
            substitute_count=0,
        ),
    ).unwrap()
    for player in (user, teammate):
        _assign_party_ticket_to_user(party.id, player, make_ticket_category)
    team = team_captain_service.create_team_for_captain(
        party.id, tournament.id, user, 'Team Ohne Limit'
    ).unwrap()
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament.id)
        .values(team_size=None)
    )
    db.session.commit()
    invite_code = db.session.scalar(
        select(DbTournamentParticipant.invite_code).filter_by(id=team.id)
    )

    assert team_invite_service.join_team_by_invite_code(
        party.id, tournament.id, invite_code, teammate
    ).is_ok()
