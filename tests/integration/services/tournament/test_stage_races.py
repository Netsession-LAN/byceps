"""
Changes of the stages at the same time – adding, deleting, planning,
generating, resetting – and a generation at the same time as a change
of the field run one after the other.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament import (
    match_generation,
    registration_service,
    stage_builder_service,
    stage_reset,
    stage_service,
    tournament_lifecycle_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
    DbTournamentStage,
)
from byceps.services.tournament.models import StageBuilderStructure, StageType
from byceps.services.tournament.seed_service import StageSeedChoices

from .race_helpers import count_ok, errors, run_at_once
from .service_test_helpers import (
    _assign_party_ticket_to_user,
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
    NO_STAGE_TIMING,
)

from tests.helpers import generate_token


# What one generation of a single elimination stage with four players
# creates.
FOUR_PLAYER_MATCH_COUNT = 4


@pytest.fixture
def make_field(admin_app, party, admin_user, make_user, make_ticket_category):
    """Return a factory for a solo duel with `count` players and the
    stages named."""

    def _make_field(count=4, stage_names=('Main Bracket',)):
        tournament = _create_solo_duel(
            party.id, admin_user, 'tournament-stage-race-', 'NS Stage Race'
        )
        stages = [
            _create_stage(
                party.id,
                tournament.id,
                admin_user,
                StageType.single_elimination,
                name,
            )
            for name in stage_names
        ]
        players = _make_users(make_user, 'NS_StRace_', count)
        _register_with_tickets(
            party.id, tournament.id, players, make_ticket_category
        )
        return tournament, stages

    return _make_field


def _order_numbers(tournament) -> list[int]:
    return list(
        db.session.scalars(
            select(DbTournamentStage.order_no)
            .filter_by(tournament_id=tournament.id)
            .order_by(DbTournamentStage.order_no)
        )
    )


def _match_count(stage) -> int:
    return db.session.scalar(
        select(func.count())
        .select_from(DbTournamentMatch)
        .filter_by(stage_id=stage.id)
    )


def _add_stage(party, tournament, admin_user):
    return lambda: stage_service.create_stage(
        party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination, name='Added', settings={}
        ),
        admin_user,
    )


def _delete_stage(party, tournament, stage, admin_user):
    return lambda: stage_service.delete_stage(
        party.id, tournament.id, stage.id, admin_user
    )


def _generate(party, tournament, stage, admin_user, options=None):
    return lambda: match_generation.generate_stage_matches(
        party.id, tournament.id, stage.id, admin_user, options
    )


def test_two_stages_added_at_once(admin_app, party, admin_user, make_field):
    tournament, _ = make_field()
    add = _add_stage(party, tournament, admin_user)

    outcomes = run_at_once(admin_app, [add, add])

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    assert _order_numbers(tournament) == [1, 2, 3]


def test_a_stage_deleted_twice_at_once(
    admin_app, party, admin_user, make_field
):
    tournament, (first, _) = make_field(stage_names=('First', 'Second'))
    delete = _delete_stage(party, tournament, first, admin_user)

    outcomes = run_at_once(admin_app, [delete, delete])

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    assert _order_numbers(tournament) == [1]


def test_a_stage_deleted_while_one_is_added(
    admin_app, party, admin_user, make_field
):
    tournament, (first, _) = make_field(stage_names=('First', 'Second'))

    outcomes = run_at_once(
        admin_app,
        [
            _delete_stage(party, tournament, first, admin_user),
            _add_stage(party, tournament, admin_user),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    assert _order_numbers(tournament) == [1, 2]


def test_a_stage_deleted_while_it_is_generated(
    admin_app, party, admin_user, make_field
):
    tournament, (stage,) = make_field()

    outcomes = run_at_once(
        admin_app,
        [
            _delete_stage(party, tournament, stage, admin_user),
            _generate(party, tournament, stage, admin_user),
        ],
    )

    assert errors(outcomes) == []
    assert outcomes[0].ok
    assert _order_numbers(tournament) == []


def _build(party, tournament, admin_user):
    return lambda: stage_builder_service.build_stage_builder_plan(
        party.id,
        tournament.id,
        StageBuilderStructure(
            main_stage_type=StageType.single_elimination, main_stage_size=8
        ),
        NO_STAGE_TIMING,
        admin_user,
    )


def _stage_names(tournament) -> list[str]:
    return list(
        db.session.scalars(
            select(DbTournamentStage.name)
            .filter_by(tournament_id=tournament.id)
            .order_by(DbTournamentStage.order_no)
        )
    )


def test_the_stage_builder_twice_at_once(
    admin_app, party, admin_user, make_field
):
    tournament, _ = make_field(stage_names=())
    build = _build(party, tournament, admin_user)

    outcomes = run_at_once(admin_app, [build, build])

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    numbers = _order_numbers(tournament)
    assert numbers == list(range(1, len(numbers) + 1))


def test_the_stage_builder_while_a_stage_is_added(
    admin_app, party, admin_user, make_field
):
    """Either the stage comes first and the builder is refused,
    or the stage is added after the planned ones."""
    tournament, _ = make_field(stage_names=())

    outcomes = run_at_once(
        admin_app,
        [
            _build(party, tournament, admin_user),
            _add_stage(party, tournament, admin_user),
        ],
    )

    assert errors(outcomes) == []
    assert outcomes[1].ok
    names = _stage_names(tournament)
    assert names[-1] == 'Added'
    assert (len(names) > 1) == outcomes[0].ok
    numbers = _order_numbers(tournament)
    assert numbers == list(range(1, len(numbers) + 1))


def test_a_stage_generated_twice_at_once(
    admin_app, party, admin_user, make_field
):
    tournament, (stage,) = make_field()
    generate = _generate(party, tournament, stage, admin_user)

    outcomes = run_at_once(admin_app, [generate, generate])

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2  # the second one generates anew
    assert _match_count(stage) == FOUR_PLAYER_MATCH_COUNT


def _bracket_participant_ids(stage) -> set:
    return set(
        db.session.scalars(
            select(DbTournamentMatchSlot.participant_id)
            .join(DbTournamentMatch)
            .filter(DbTournamentMatch.stage_id == stage.id)
            .filter(DbTournamentMatchSlot.participant_id.is_not(None))
        )
    )


def test_a_stage_generated_while_a_player_registers(
    admin_app, party, admin_user, make_user, make_ticket_category, make_field
):
    """The bracket is drawn for the field as it is."""
    tournament, (stage,) = make_field(count=4)
    newcomer = make_user('NS_StRaceNew_' + generate_token())
    _assign_party_ticket_to_user(party.id, newcomer, make_ticket_category)
    players_before = set(_seeds(tournament))

    outcomes = run_at_once(
        admin_app,
        [
            _generate(party, tournament, stage, admin_user),
            lambda: registration_service.register_user(
                party.id, tournament.id, newcomer
            ),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    newcomer_id = db.session.scalar(
        select(DbTournamentParticipant.id).filter_by(
            tournament_id=tournament.id, user_id=newcomer.id
        )
    )
    in_bracket = _bracket_participant_ids(stage)
    assert in_bracket - {newcomer_id} == players_before


def test_a_stage_reset_twice_at_once(admin_app, party, admin_user, make_field):
    """The structure side of the race."""
    tournament, (stage,) = make_field()
    _publish(party.id, tournament.id, admin_user)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    def reset():
        return stage_reset.reset_stage(
            party.id, tournament.id, stage.id, admin_user
        )

    outcomes = run_at_once(admin_app, [reset, reset])

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1


def _seeds(tournament) -> dict:
    return dict(
        db.session.execute(
            select(
                DbTournamentParticipant.id, DbTournamentParticipant.seed
            ).filter_by(tournament_id=tournament.id)
        ).all()
    )


def test_a_refused_generation_leaves_the_seeds(
    admin_app, party, admin_user, make_field
):
    """Seeds and matches in one step; a generation refused
    because the tournament was canceled at the same time sets no
    seeds."""
    tournament, (stage,) = make_field()
    _publish(party.id, tournament.id, admin_user)
    participant_ids = list(_seeds(tournament))
    seeds_before = _seeds(tournament)
    options = match_generation.StageMatchGenerationOptions(
        seed_choices=StageSeedChoices(
            auto_seed_participant_ids=[],
            manual_seed_by_participant_id={
                participant_id: number
                for number, participant_id in enumerate(
                    reversed(participant_ids), start=1
                )
            },
        )
    )

    outcomes = run_at_once(
        admin_app,
        [
            _generate(party, tournament, stage, admin_user, options),
            lambda: tournament_lifecycle_service.cancel_tournament(
                party.id, tournament.id, admin_user
            ),
        ],
    )

    assert errors(outcomes) == []
    if not outcomes[0].ok:
        assert _seeds(tournament) == seeds_before
    else:
        assert _match_count(stage) == FOUR_PLAYER_MATCH_COUNT
