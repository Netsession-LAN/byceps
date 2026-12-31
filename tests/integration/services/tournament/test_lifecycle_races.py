"""
Steps of the lifecycle at the same time – with each other and with a
change of the structure or the field – run one after the other: the
second one sees the outcome of the first and is refused as it would be
if it had come later.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament import (
    match_generation,
    participant_admin_addition,
    registration_service,
    stage_reset,
    stage_service,
    tournament_lifecycle_service as lifecycle,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentAuditLog,
    DbTournamentStage,
)
from byceps.services.tournament.models import (
    StageStatus,
    StageType,
    TournamentStatus,
)

from .race_helpers import count_ok, errors, run_at_once
from .service_test_helpers import (
    _assign_party_ticket_to_user,
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
    _report_as_admin,
)

from tests.helpers import generate_token


@pytest.fixture
def make_field(admin_app, party, admin_user, make_user, make_ticket_category):
    """Return a factory for a solo duel with a single elimination stage
    and `count` players."""

    def _make_field(count=4):
        tournament = _create_solo_duel(
            party.id, admin_user, 'tournament-race-', 'NS Lifecycle Race'
        )
        stage = _create_stage(
            party.id,
            tournament.id,
            admin_user,
            StageType.single_elimination,
            'Main Bracket',
        )
        players = _make_users(make_user, 'NS_LcRace_', count)
        _register_with_tickets(
            party.id, tournament.id, players, make_ticket_category
        )
        return tournament, stage, players

    return _make_field


def _status(tournament):
    db.session.expire_all()
    db_tournament = db.session.get(DbTournament, tournament.id)
    return None if db_tournament is None else db_tournament.status


def _audit_count(object_id, action) -> int:
    return db.session.scalar(
        select(func.count())
        .select_from(DbTournamentAuditLog)
        .filter_by(object_id=object_id, action=action)
    )


def _stage_statuses(tournament) -> set[str]:
    return set(
        db.session.scalars(
            select(DbTournamentStage.status).filter_by(
                tournament_id=tournament.id
            )
        )
    )


def _played_to_the_end(party, admin_user, tournament, stage):
    """Publish, generate and report the only match of two players."""
    _publish(party.id, tournament.id, admin_user)
    match = _generate_matches(party.id, tournament.id, stage.id, admin_user)[0]
    assert _report_as_admin(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        idempotency_key='race-final',
        winner_slot=1,
        score={'display': '1:0', 'slots': {'1': 1, '2': 0}},
    ).is_ok()


def test_publishing_twice_at_once(admin_app, party, admin_user, make_field):
    tournament, _, _ = make_field()

    def publish():
        return lifecycle.publish_tournament(party.id, tournament.id, admin_user)

    outcomes = run_at_once(admin_app, [publish, publish])

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    assert _audit_count(tournament.id, 'tournament_published') == 1


def test_going_back_to_draft_twice_at_once(
    admin_app, party, admin_user, make_field
):
    tournament, _, _ = make_field()
    _publish(party.id, tournament.id, admin_user)

    def unpublish():
        return lifecycle.unpublish_tournament(
            party.id, tournament.id, admin_user
        )

    outcomes = run_at_once(admin_app, [unpublish, unpublish])

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    assert _audit_count(tournament.id, 'tournament_unpublished') == 1


@pytest.mark.parametrize('other', ['close', 'cancel'])
def test_closing_while_closing_or_canceling(
    admin_app, party, admin_user, make_field, other
):
    tournament, stage, _ = make_field(2)
    _played_to_the_end(party, admin_user, tournament, stage)
    steps = {
        'close': lifecycle.close_tournament,
        'cancel': lifecycle.cancel_tournament,
    }

    outcomes = run_at_once(
        admin_app,
        [
            lambda: lifecycle.close_tournament(
                party.id, tournament.id, admin_user
            ),
            lambda: steps[other](party.id, tournament.id, admin_user),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    if _status(tournament) == TournamentStatus.canceled.value:
        assert _stage_statuses(tournament) != {StageStatus.closed.value}


@pytest.mark.parametrize('other', ['delete', 'publish'])
def test_deleting_while_deleting_or_publishing(
    admin_app, party, admin_user, make_field, other
):
    tournament, _, _ = make_field()
    steps = {
        'delete': lifecycle.delete_tournament,
        'publish': lifecycle.publish_tournament,
    }

    outcomes = run_at_once(
        admin_app,
        [
            lambda: lifecycle.delete_tournament(
                party.id, tournament.id, admin_user
            ),
            lambda: steps[other](party.id, tournament.id, admin_user),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1


def test_publishing_while_the_stage_is_deleted(
    admin_app, party, admin_user, make_field
):
    tournament, stage, _ = make_field()

    outcomes = run_at_once(
        admin_app,
        [
            lambda: lifecycle.publish_tournament(
                party.id, tournament.id, admin_user
            ),
            lambda: stage_service.delete_stage(
                party.id, tournament.id, stage.id, admin_user
            ),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1


def test_publishing_while_a_player_deregisters(
    admin_app, party, admin_user, make_field
):
    tournament, _, players = make_field(2)

    outcomes = run_at_once(
        admin_app,
        [
            lambda: lifecycle.publish_tournament(
                party.id, tournament.id, admin_user
            ),
            lambda: registration_service.deregister_user(
                party.id, tournament.id, players[0]
            ),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1


def test_closing_while_the_stage_is_reset(
    admin_app, party, admin_user, make_field
):
    """The structure side of the race."""
    tournament, stage, _ = make_field(2)
    _played_to_the_end(party, admin_user, tournament, stage)

    outcomes = run_at_once(
        admin_app,
        [
            lambda: lifecycle.close_tournament(
                party.id, tournament.id, admin_user
            ),
            lambda: stage_reset.reset_stage(
                party.id, tournament.id, stage.id, admin_user
            ),
        ],
    )

    assert errors(outcomes) == []
    if _status(tournament) == TournamentStatus.closed.value:
        assert _stage_statuses(tournament) == {StageStatus.closed.value}


def test_going_back_to_draft_while_the_stage_is_generated(
    admin_app, party, admin_user, make_field
):
    """The structure side of the race."""
    tournament, stage, _ = make_field()
    _publish(party.id, tournament.id, admin_user)

    outcomes = run_at_once(
        admin_app,
        [
            lambda: lifecycle.unpublish_tournament(
                party.id, tournament.id, admin_user
            ),
            lambda: match_generation.generate_stage_matches(
                party.id, tournament.id, stage.id, admin_user
            ),
        ],
    )

    assert errors(outcomes) == []
    if _status(tournament) == TournamentStatus.draft.value:
        assert StageStatus.live.value not in _stage_statuses(tournament)


@pytest.mark.parametrize('other', ['add_stage', 'add_player', 'remove_stage'])
def test_deleting_while_the_structure_or_field_changes(
    admin_app, party, admin_user, make_user, make_ticket_category, make_field,
    other,
):  # fmt: skip
    """The structure side of the race."""
    tournament, stage, _ = make_field()
    newcomer = make_user('NS_LcRaceNew_' + generate_token())
    _assign_party_ticket_to_user(party.id, newcomer, make_ticket_category)
    changes = {
        'add_stage': lambda: stage_service.create_stage(
            party.id,
            tournament.id,
            stage_service.StageDetails(
                type=StageType.single_elimination, name='Late', settings={}
            ),
            admin_user,
        ),
        'add_player': lambda: (
            participant_admin_addition.add_user_participant_by_admin(
                party.id, tournament.id, newcomer, admin_user
            )
        ),
        'remove_stage': lambda: stage_service.delete_stage(
            party.id, tournament.id, stage.id, admin_user
        ),
    }

    outcomes = run_at_once(
        admin_app,
        [
            lambda: lifecycle.delete_tournament(
                party.id, tournament.id, admin_user
            ),
            changes[other],
        ],
    )

    assert errors(outcomes) == []
    assert outcomes[0].ok
