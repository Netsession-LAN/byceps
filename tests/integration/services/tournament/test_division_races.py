"""
Changes of the divisions at the same time run one after the other:
the outcome is one of those the two actions have one after the other.
Two actions that take the same name or stage get one refusal, no
server error.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament import match_generation
from byceps.services.tournament.divisions import (
    division_service,
    division_stages,
)
from byceps.services.tournament.divisions.dbmodels import (
    DbTournamentDivision,
    DbTournamentDivisionParticipant,
)
from byceps.services.tournament.divisions.models import DivisionFields
from byceps.services.tournament.models import StageType

from .division_helpers import (
    assign,
    create_division,
    create_division_with_stage,
    create_tournament,
    drawn_in,
    members_of,
    register_players,
)
from .race_helpers import count_ok, errors, run_at_once
from .service_test_helpers import _create_stage


def _assignment_rows(participant_id) -> int:
    db.session.expire_all()
    return db.session.scalar(
        select(func.count())
        .select_from(DbTournamentDivisionParticipant)
        .filter_by(participant_id=participant_id)
    )


def _divisions_named(tournament_id, name) -> int:
    db.session.expire_all()
    return db.session.scalar(
        select(func.count())
        .select_from(DbTournamentDivision)
        .filter_by(tournament_id=tournament_id, name=name)
    )


def test_assign_against_draw(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    division, stage = create_division_with_stage(
        party, tournament, admin_user, 'Day 1'
    )
    _, participant_ids = register_players(
        party, tournament, make_user, make_ticket_category, 5
    )
    for participant_id in participant_ids[:4]:
        assign(party, tournament, admin_user, participant_id, division.id)
    late = participant_ids[4]

    outcomes = run_at_once(
        admin_app,
        [
            lambda: assign(party, tournament, admin_user, late, division.id),
            lambda: match_generation.generate_stage_matches(
                party.id, tournament.id, stage.id, admin_user
            ),
        ],
    )

    assert errors(outcomes) == []
    assert outcomes[1].ok
    drawn = drawn_in(stage.id)
    assert drawn == members_of(division.id)
    assert (late in drawn) == outcomes[0].ok


def test_assign_against_assign_of_the_same_participant(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    first = create_division(party, tournament, admin_user, 'Day 1')
    second = create_division(party, tournament, admin_user, 'Day 2')
    _, (participant_id,) = register_players(
        party, tournament, make_user, make_ticket_category, 1
    )

    outcomes = run_at_once(
        admin_app,
        [
            lambda: assign(
                party, tournament, admin_user, participant_id, first.id
            ),
            lambda: assign(
                party, tournament, admin_user, participant_id, second.id
            ),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    assert _assignment_rows(participant_id) == 1


def test_assign_against_assign_into_the_last_place(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    division = create_division(
        party, tournament, admin_user, 'Day 1', participant_limit=2
    )
    _, participant_ids = register_players(
        party, tournament, make_user, make_ticket_category, 3
    )
    assign(party, tournament, admin_user, participant_ids[0], division.id)

    outcomes = run_at_once(
        admin_app,
        [
            lambda participant_id=participant_id: assign(
                party, tournament, admin_user, participant_id, division.id
            )
            for participant_id in participant_ids[1:]
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    assert len(members_of(division.id)) == 2


def test_delete_division_against_assign(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    division = create_division(party, tournament, admin_user, 'Day 1')
    _, (participant_id,) = register_players(
        party, tournament, make_user, make_ticket_category, 1
    )

    outcomes = run_at_once(
        admin_app,
        [
            lambda: division_service.delete_division(
                party.id, tournament.id, division.id, admin_user
            ),
            lambda: assign(
                party, tournament, admin_user, participant_id, division.id
            ),
        ],
    )

    assert errors(outcomes) == []
    assert outcomes[0].ok
    assert _assignment_rows(participant_id) == 0


def test_two_divisions_with_the_same_name_at_once(admin_app, party, admin_user):
    tournament = create_tournament(party, admin_user)

    outcomes = run_at_once(
        admin_app,
        [
            lambda: division_service.create_division(
                party.id,
                tournament.id,
                DivisionFields(name='Day 1'),
                admin_user,
            )
        ]
        * 2,
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    assert _divisions_named(tournament.id, 'Day 1') == 1


def test_two_divisions_with_other_names_at_once(admin_app, party, admin_user):
    tournament = create_tournament(party, admin_user)

    outcomes = run_at_once(
        admin_app,
        [
            lambda name=name: division_service.create_division(
                party.id, tournament.id, DivisionFields(name=name), admin_user
            )
            for name in ('Day 1', 'Day 2')
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    positions = {outcome.value.unwrap().position for outcome in outcomes}
    assert positions == {1, 2}


def test_one_stage_for_two_divisions_at_once(admin_app, party, admin_user):
    tournament = create_tournament(party, admin_user)
    divisions = [
        create_division(party, tournament, admin_user, name)
        for name in ('Day 1', 'Day 2')
    ]
    stage = _create_stage(
        party.id, tournament.id, admin_user, StageType.single_elimination, 'SE'
    )

    outcomes = run_at_once(
        admin_app,
        [
            lambda division=division: division_stages.set_division_stage(
                party.id, tournament.id, division.id, stage.id, admin_user
            )
            for division in divisions
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    db.session.expire_all()
    assert (
        db.session.scalar(
            select(func.count())
            .select_from(DbTournamentDivision)
            .filter_by(stage_id=stage.id)
        )
        == 1
    )
