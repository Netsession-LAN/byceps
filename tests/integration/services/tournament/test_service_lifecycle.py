"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import select, update

from byceps.database import db
from byceps.services.tournament import (
    match_generation,
    match_queries,
    result_service,
    tournament_admin_service,
    tournament_lifecycle_service,
    tournament_prize_service,
    tournament_queries,
    tournament_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentAdmin,
    DbTournamentPrize,
)
from byceps.services.tournament.models import (
    CoinChargeMode,
    RuleTemplateBodyFormat,
    StageStatus,
    StageType,
    TournamentStatus,
)

from .service_test_helpers import (
    _coins,
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_coin_team_tournament,
    _publish,
    _register_with_tickets,
    _report_as_admin,
)

from tests.helpers import generate_token


def _setup_main_bracket(
    party, admin_user, labels, players, make_ticket_category
):
    """Create a solo duel (`labels` is slug prefix and title) with a single
    elimination stage and register the players."""
    slug_prefix, title = labels
    tournament = _create_solo_duel(party.id, admin_user, slug_prefix, title)
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main Bracket',
    )
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    return tournament, stage


def test_admin_can_delete_tournament_with_existing_data(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    challenger = make_user('NS_Delete_' + generate_token())

    tournament, stage = _setup_main_bracket(
        party,
        admin_user,
        ('tournament-delete-', 'NS Delete Demo'),
        [user, challenger],
        make_ticket_category,
    )
    assert match_generation.generate_stage_matches(
        party.id, tournament.id, stage.id, admin_user
    ).is_ok()

    delete_result = tournament_lifecycle_service.delete_tournament(
        party.id, tournament.id, admin_user
    )
    assert delete_result.is_ok()

    assert (
        tournament_service.find_tournament_for_party(party.id, tournament.id)
        is None
    )
    assert not tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    )
    assert not tournament_queries.get_participants_for_tournament(
        party.id, tournament.id
    )
    assert not match_queries.get_matches_for_tournament(party.id, tournament.id)


def test_delete_tournament_removes_admins_and_prizes(
    admin_app, party, admin_user, user
):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-delete-refs-', 'NS Delete References'
    )

    assert tournament_admin_service.set_tournament_admin_user_ids(
        party.id, tournament.id, {user.id}, admin_user
    ).is_ok()
    assert tournament_prize_service.create_tournament_prize(
        tournament.id, 1, RuleTemplateBodyFormat.markdown, 'First prize'
    ).is_ok()

    delete_result = tournament_lifecycle_service.delete_tournament(
        party.id, tournament.id, admin_user
    )
    assert delete_result.is_ok()

    def _count(model, **filters):
        return len(db.session.scalars(select(model).filter_by(**filters)).all())

    assert _count(DbTournamentAdmin, tournament_id=tournament.id) == 0
    assert _count(DbTournamentPrize, tournament_id=tournament.id) == 0


def test_admin_can_unpublish_live_tournament_without_results(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    challenger = make_user('NS_Unpublish_' + generate_token())

    tournament, stage = _setup_main_bracket(
        party,
        admin_user,
        ('tournament-unpublish-', 'NS Unpublish Demo'),
        [user, challenger],
        make_ticket_category,
    )

    published_tournament = _publish(party.id, tournament.id, admin_user)
    assert published_tournament.status == TournamentStatus.live

    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    stages_before_unpublish = tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    )
    assert stages_before_unpublish
    assert stages_before_unpublish[0].status == StageStatus.live

    unpublish_result = tournament_lifecycle_service.unpublish_tournament(
        party.id, tournament.id, admin_user
    )
    assert unpublish_result.is_ok()
    assert unpublish_result.unwrap().status == TournamentStatus.draft

    stages_after_unpublish = tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    )
    assert stages_after_unpublish
    assert stages_after_unpublish[0].status == StageStatus.draft


def test_admin_cannot_unpublish_tournament_after_result_was_reported(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    challenger = make_user('NS_UnpublishBlock_' + generate_token())

    tournament, stage = _setup_main_bracket(
        party,
        admin_user,
        ('tournament-unpublish-block-', 'NS Unpublish Block Demo'),
        [user, challenger],
        make_ticket_category,
    )

    _publish(party.id, tournament.id, admin_user)

    match = _generate_matches(party.id, tournament.id, stage.id, admin_user)[0]

    walkover_result = result_service.apply_walkover_result(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        result_service.WalkoverSubmission(
            winner_slot=1,
            idempotency_key='unpublish-walkover-key',
            comment='Admin walkover.',
        ),
    )
    assert walkover_result.is_ok()

    unpublish_result = tournament_lifecycle_service.unpublish_tournament(
        party.id, tournament.id, admin_user
    )
    assert unpublish_result.is_err()
    assert (
        'nicht mehr zurück in den entwurf'
        in unpublish_result.unwrap_err().lower()
    )


def test_tournament_cannot_be_closed_while_matches_are_open(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    opponent = make_user('NS_Close_' + generate_token())
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-close-', 'NS Close'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main',
    )
    _register_with_tickets(
        party.id, tournament.id, [user, opponent], make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    final = _generate_matches(party.id, tournament.id, stage.id, admin_user)[0]

    blocked = tournament_lifecycle_service.close_tournament(
        party.id, tournament.id, admin_user
    )
    assert blocked.is_err()
    assert 'noch 1 Matches offen' in blocked.unwrap_err()

    assert _report_as_admin(
        party.id,
        tournament.id,
        final.id,
        admin_user,
        idempotency_key='close-final',
        winner_slot=1,
        score={'display': '1:0', 'slots': {'1': 1, '2': 0}},
    ).is_ok()

    assert tournament_lifecycle_service.close_tournament(
        party.id, tournament.id, admin_user
    ).is_ok()


@pytest.mark.parametrize(
    ('status', 'deletable'),
    [
        (TournamentStatus.draft, True),
        (TournamentStatus.live, False),
        (TournamentStatus.closed, False),
        (TournamentStatus.canceled, True),
    ],
)
def test_delete_tournament_only_in_draft_or_canceled(
    admin_app, party, admin_user, status, deletable
):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-del-', 'NS Delete'
    )
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament.id)
        .values(status=status.value)
    )
    db.session.commit()

    result = tournament_lifecycle_service.delete_tournament(
        party.id, tournament.id, admin_user
    )

    assert result.is_ok() == deletable
    still_there = db.session.get(DbTournament, tournament.id)
    assert (still_there is None) == deletable


def test_canceling_a_tournament_refunds_all_coins(
    admin_app, isolated_party, admin_user, make_user, make_ticket_category
):
    party = isolated_party
    tournament, _, captain, mate = _make_coin_team_tournament(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        CoinChargeMode.all_members,
    )
    assert _coins(party, captain) == 7
    assert _coins(party, mate) == 7

    assert tournament_lifecycle_service.cancel_tournament(
        party.id, tournament.id, admin_user
    ).is_ok()

    assert _coins(party, captain) == 10
    assert _coins(party, mate) == 10
