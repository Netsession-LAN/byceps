"""
Shared helpers for the tournament service integration tests.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from dataclasses import replace

from sqlalchemy import select

from byceps.database import db
from byceps.services.ticketing import (
    ticket_creation_service,
    ticket_user_management_service,
)
from byceps.services.tournament import (
    coin_service,
    match_generation,
    match_queries,
    registration_service,
    registration_validation,
    result_service,
    stage_service,
    team_captain_service,
    team_invite_service,
    tournament_lifecycle_service,
    tournament_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentParticipant,
)
from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
    RegistrationMode,
    TournamentMode,
)
from byceps.services.tournament.stage_builder_timing import StageTiming
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token


NO_STAGE_TIMING = StageTiming(
    match_duration_minutes=None,
    max_matches_per_round=None,
    break_between_rounds_minutes=None,
)


def _assign_party_ticket_to_user(party_id, user, make_ticket_category) -> None:
    category = make_ticket_category(party_id, 'NS-Ticket-' + generate_token())
    ticket = ticket_creation_service.create_ticket(category, user)
    appoint_result = ticket_user_management_service.appoint_user(
        ticket.id, user, user
    )
    assert appoint_result.is_ok()


def _complete_ready_matches(
    party_id, tournament_id, admin_user, *, excluded_match_ids
) -> None:
    """Report slot 1 as winner for every ready match (except the excluded
    ones) until no such match is left."""
    for _ in range(100):
        ready_matches = [
            match
            for match in match_queries.get_matches_for_tournament(
                party_id, tournament_id
            )
            if match.state.value == 'ready'
            and match.id not in excluded_match_ids
        ]
        if not ready_matches:
            return

        for match in ready_matches:
            result = result_service.report_result(
                party_id,
                tournament_id,
                match.id,
                result_service.ResultSubmission(
                    actor_user_id=admin_user.id,
                    idempotency_key='complete-ready-' + generate_token(),
                    winner_slot=1,
                    score={'display': '1:0'},
                    actor_is_admin_or_referee=True,
                    admin_comment='Test bracket progression',
                ),
            )
            assert result.is_ok()

    raise AssertionError('Bracket did not settle.')


def _make_coin_team_tournament(
    party, admin_user, make_user, make_ticket_category, coin_charge_mode
):
    """Team tournament (size 2, 3 coins) with a complete team that pays
    according to `coin_charge_mode`; returns (tournament, team, captain,
    mate)."""
    assert coin_service.configure_coin_settings(
        party.id,
        admin_user,
        enabled=True,
        default_coin_amount=10,
        ticket_category_coin_amounts={},
    ).is_ok()
    tournament = tournament_service.create_tournament(
        party.id,
        'tournament-coins-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Coins',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.team_captain_managed,
            team_size=2,
            substitute_count=0,
            coin_cost=3,
            coin_charge_mode=coin_charge_mode,
        ),
    ).unwrap()
    captain = make_user('NS_CoinCap_' + generate_token())
    mate = make_user('NS_CoinMate_' + generate_token())
    for player in (captain, mate):
        _assign_party_ticket_to_user(party.id, player, make_ticket_category)
    team = team_captain_service.create_team_for_captain(
        party.id, tournament.id, captain, 'Coin Team'
    ).unwrap()
    invite_code = db.session.scalar(
        select(DbTournamentParticipant.invite_code).filter_by(id=team.id)
    )
    assert team_invite_service.join_team_by_invite_code(
        party.id, tournament.id, invite_code, mate
    ).is_ok()
    return tournament, team, captain, mate


def _coins(party, user) -> int:
    return coin_service.get_user_coin_balance(party.id, user.id).available_coins


def _admin_report(party_id, tournament_id, match, admin_user, winner_slot, key):
    points = {'1': int(winner_slot == 1) + 1, '2': int(winner_slot == 2) + 1}
    return result_service.report_result(
        party_id,
        tournament_id,
        match.id,
        result_service.ResultSubmission(
            actor_user_id=admin_user.id,
            idempotency_key=key,
            winner_slot=winner_slot,
            score={'display': f'{points["1"]}:{points["2"]}', 'slots': points},
            actor_is_admin_or_referee=True,
            admin_comment='Korrektur',
        ),
    )


def _field_values_of(tournament, **changes) -> TournamentFieldValues:
    """Return the tournament's current field values with `changes`."""
    values = TournamentFieldValues(
        mode=tournament.mode,
        registration_mode=tournament.registration_mode,
        title=tournament.title,
        subtitle=tournament.subtitle,
        logo_url=tournament.logo_url,
        is_sponsored=False,
        sponsor_logo_url=None,
        game=tournament.game,
        starts_at=tournament.starts_at,
        visible_on_site=True,
        registration_open=tournament.registration_open,
        rules_page_slug=tournament.rules_page_slug,
        registration_deadline=tournament.registration_deadline,
        roster_lock_at=tournament.roster_lock_at,
        checkin_open_at=tournament.checkin_open_at,
        checkin_close_at=tournament.checkin_close_at,
        team_size=tournament.team_size,
        substitute_count=None,
        participant_limit=tournament.participant_limit,
        coin_cost=0,
        coin_refund_policy=CoinRefundPolicy.until_tournament_end,
        coin_charge_mode=CoinChargeMode.captain_only,
    )
    return replace(values, **changes)


def _create_tournament(party_id, admin_user, slug_prefix, **fields):
    """Create a tournament with a unique slug from `slug_prefix`."""
    create_result = tournament_service.create_tournament(
        party_id,
        slug_prefix + generate_token().lower(),
        admin_user,
        TournamentFieldValues(**fields),
    )
    assert create_result.is_ok()
    return create_result.unwrap()


def _create_solo_duel(party_id, admin_user, slug_prefix, title, **fields):
    """Create a duel tournament with solo registration."""
    return _create_tournament(
        party_id,
        admin_user,
        slug_prefix,
        title=title,
        mode=TournamentMode.duel,
        registration_mode=RegistrationMode.solo,
        **fields,
    )


def _create_team_duel(party_id, admin_user, slug_prefix, title, **fields):
    """Create a duel tournament with captain-managed teams."""
    return _create_tournament(
        party_id,
        admin_user,
        slug_prefix,
        title=title,
        mode=TournamentMode.duel,
        registration_mode=RegistrationMode.team_captain_managed,
        **fields,
    )


def _create_stage(
    party_id, tournament_id, admin_user, stage_type, name, settings=None
):
    """Create a stage and return it."""
    stage_result = stage_service.create_stage(
        party_id,
        tournament_id,
        stage_service.StageDetails(
            type=stage_type, name=name, settings=settings or {}
        ),
        admin_user,
    )
    assert stage_result.is_ok()
    return stage_result.unwrap()


def _make_users(make_user, screen_name_prefix, count):
    return [
        make_user(screen_name_prefix + generate_token()) for _ in range(count)
    ]


def _give_tickets(party_id, users, make_ticket_category) -> None:
    for ticket_user in users:
        _assign_party_ticket_to_user(
            party_id, ticket_user, make_ticket_category
        )


def _register_users(party_id, tournament_id, users) -> None:
    for registrant in users:
        assert registration_service.register_user(
            party_id, tournament_id, registrant
        ).is_ok()


def _register_with_tickets(
    party_id, tournament_id, users, make_ticket_category
) -> None:
    """Give every user a party ticket, then register them in order."""
    _give_tickets(party_id, users, make_ticket_category)
    _register_users(party_id, tournament_id, users)


def _publish(party_id, tournament_id, admin_user):
    publish_result = tournament_lifecycle_service.publish_tournament(
        party_id, tournament_id, admin_user
    )
    assert publish_result.is_ok()
    return publish_result.unwrap()


def _generate_matches(party_id, tournament_id, stage_id, admin_user):
    generation_result = match_generation.generate_stage_matches(
        party_id, tournament_id, stage_id, admin_user
    )
    assert generation_result.is_ok()
    return generation_result.unwrap()


def _report_as_admin(party_id, tournament_id, match_id, admin_user, **fields):
    """Report a result as admin; `fields` go into the submission."""
    return result_service.report_result(
        party_id,
        tournament_id,
        match_id,
        result_service.ResultSubmission(
            actor_user_id=admin_user.id,
            actor_is_admin_or_referee=True,
            **fields,
        ),
    )


def _report_as_player(party_id, tournament_id, match_id, player, **fields):
    """Report a result as player; `fields` go into the submission."""
    return result_service.report_result(
        party_id,
        tournament_id,
        match_id,
        result_service.ResultSubmission(actor_user_id=player.id, **fields),
    )


def _matches_with_slots(party_id, tournament_id):
    """Return the tournament's matches and their slots by match ID."""
    matches = match_queries.get_matches_for_tournament(party_id, tournament_id)
    slots_by_match_id = match_queries.get_match_slots(
        {match.id for match in matches}
    )
    return matches, slots_by_match_id


def _invite_code(participant_id):
    return db.session.scalar(
        select(DbTournamentParticipant.invite_code).filter_by(id=participant_id)
    )


def _participant_status(participant_id):
    return db.session.scalar(
        select(DbTournamentParticipant.status).filter_by(id=participant_id)
    )


def _team_member_user_ids(participant_id) -> set:
    members = registration_validation.get_team_members_for_participants(
        {participant_id}
    )
    return {member.user_id for member in members.get(participant_id, [])}
