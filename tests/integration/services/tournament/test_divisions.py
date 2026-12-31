"""
Divisions: each stage that plays a division draws its participants
only – for every number of participants a division can have.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import gettext
import pytest

from byceps.services.tournament import (
    field_membership,
    match_generation,
    tournament_lifecycle_service,
)
from byceps.services.tournament.divisions import (
    division_distribution,
    division_queries,
    division_service,
    division_stages,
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
from .service_test_helpers import _create_stage, _generate_matches


# 0, 1, 2^n - 1, 2^n + 1, a full bracket
FIELD_SIZES = [0, 1, 3, 5, 7, 8, 9]


@pytest.mark.parametrize('division_count', [2, 4])
@pytest.mark.parametrize('size', FIELD_SIZES)
def test_each_stage_draws_its_division_only(
    party, admin_user, make_user, make_ticket_category, division_count, size
):
    tournament = create_tournament(party, admin_user)
    divisions = [
        create_division_with_stage(
            party, tournament, admin_user, f'Day {no}', participant_limit=9
        )
        for no in range(1, division_count + 1)
    ]
    register_players(
        party,
        tournament,
        make_user,
        make_ticket_category,
        size * division_count,
    )

    distributed = division_distribution.distribute_participants(
        party.id, tournament.id, admin_user
    )

    assert distributed.unwrap() == size * division_count
    for division, stage in divisions:
        members = members_of(division.id)
        assert len(members) == size
        result = match_generation.generate_stage_matches(
            party.id, tournament.id, stage.id, admin_user
        )
        if size < 2:
            assert result.is_err()
            assert drawn_in(stage.id) == set()
        else:
            assert result.is_ok(), result
            assert drawn_in(stage.id) == members


def test_a_division_takes_no_more_than_its_limit(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    first = create_division(
        party, tournament, admin_user, 'Day 1', participant_limit=3
    )
    second = create_division(
        party, tournament, admin_user, 'Day 2', participant_limit=3
    )
    _, participant_ids = register_players(
        party, tournament, make_user, make_ticket_category, 8
    )

    for participant_id in participant_ids[:3]:
        assert assign(party, tournament, admin_user, participant_id, first.id)
    refused = assign(
        party, tournament, admin_user, participant_ids[3], first.id
    )
    distributed = division_distribution.distribute_participants(
        party.id, tournament.id, admin_user
    )

    assert refused.is_err()
    assert distributed.unwrap() == 3
    assert len(members_of(first.id)) == 3
    assert len(members_of(second.id)) == 3


def test_distribution_fills_the_emptiest_division_first(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    divisions = [
        create_division(party, tournament, admin_user, f'Group {no}')
        for no in range(1, 4)
    ]
    _, participant_ids = register_players(
        party, tournament, make_user, make_ticket_category, 7
    )
    assign(party, tournament, admin_user, participant_ids[0], divisions[0].id)
    assign(party, tournament, admin_user, participant_ids[1], divisions[0].id)

    assert (
        division_distribution.distribute_participants(
            party.id, tournament.id, admin_user
        ).unwrap()
        == 5
    )

    sizes = [len(members_of(division.id)) for division in divisions]
    assert sizes == [3, 2, 2]


def test_participants_in_no_division_are_not_drawn(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    division, stage = create_division_with_stage(
        party, tournament, admin_user, 'Day 1'
    )
    _, participant_ids = register_players(
        party, tournament, make_user, make_ticket_category, 6
    )
    for participant_id in participant_ids[:4]:
        assign(party, tournament, admin_user, participant_id, division.id)

    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    assert drawn_in(stage.id) == set(participant_ids[:4])


def test_a_drawn_division_keeps_its_participants_and_stage(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    division, stage = create_division_with_stage(
        party, tournament, admin_user, 'Day 1'
    )
    other = create_division(party, tournament, admin_user, 'Day 2')
    _, participant_ids = register_players(
        party, tournament, make_user, make_ticket_category, 4
    )
    for participant_id in participant_ids:
        assign(party, tournament, admin_user, participant_id, division.id)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    moved = assign(party, tournament, admin_user, participant_ids[0], other.id)
    unlinked = division_stages.set_division_stage(
        party.id, tournament.id, division.id, None, admin_user
    )
    deleted = division_service.delete_division(
        party.id, tournament.id, division.id, admin_user
    )

    assert moved.is_err()
    assert unlinked.is_err()
    assert deleted.is_err()
    assert members_of(division.id) == set(participant_ids)


def test_deleting_a_division_frees_its_participants(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    division = create_division(party, tournament, admin_user, 'Day 1')
    _, participant_ids = register_players(
        party, tournament, make_user, make_ticket_category, 2
    )
    assign(party, tournament, admin_user, participant_ids[0], division.id)

    assert division_service.delete_division(
        party.id, tournament.id, division.id, admin_user
    ).is_ok()

    assert members_of(division.id) == set()
    second = create_division(party, tournament, admin_user, 'Day 1')
    assert second.position == 1


def test_only_a_stage_of_the_whole_field_plays_a_division(party, admin_user):
    tournament = create_tournament(party, admin_user)
    division = create_division(party, tournament, admin_user, 'Day 1')
    other = create_division(party, tournament, admin_user, 'Day 2')
    source = _create_stage(
        party.id, tournament.id, admin_user, StageType.swiss, 'A'
    )
    qualified = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main',
        {
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(source.id)],
            'qualifier_top_n': 2,
        },
    )

    refused = division_stages.set_division_stage(
        party.id, tournament.id, division.id, qualified.id, admin_user
    )
    linked = division_stages.set_division_stage(
        party.id, tournament.id, division.id, source.id, admin_user
    )
    taken = division_stages.set_division_stage(
        party.id, tournament.id, other.id, source.id, admin_user
    )

    assert refused.is_err()
    assert linked.is_ok()
    assert taken.unwrap_err() == gettext(
        'This stage already plays another division.'
    )


@pytest.mark.parametrize(
    ('fields', 'message'),
    [
        (
            {'name': '  '},
            'Please enter a name of at most %(length)s characters.',
        ),
        (
            {'name': 'A', 'participant_limit': 0},
            'The participant limit must be at least 1.',
        ),
        (
            {'name': 'A', 'checkin_open_at': None, 'checkin_close_at': 'x'},
            'Please enter both the start and the end of the check-in.',
        ),
    ],
)
def test_invalid_fields_are_refused(party, admin_user, fields, message):
    tournament = create_tournament(party, admin_user)
    result = division_service.create_division(
        party.id, tournament.id, DivisionFields(**fields), admin_user
    )

    assert result.unwrap_err() == gettext(message, length=40)


def test_a_name_is_taken_once_per_tournament(party, admin_user):
    tournament = create_tournament(party, admin_user)
    division = create_division(party, tournament, admin_user, 'Day 1')
    other = create_division(party, tournament, admin_user, 'Day 2')

    created = division_service.create_division(
        party.id, tournament.id, DivisionFields(name='Day  1'), admin_user
    )
    renamed = division_service.update_division(
        party.id,
        tournament.id,
        other.id,
        DivisionFields(name='Day 1'),
        admin_user,
    )

    assert created.unwrap_err() == gettext(
        'A division with this name already exists.'
    )
    assert renamed.unwrap_err() == gettext(
        'A division with this name already exists.'
    )
    assert division.position == 1
    assert other.position == 2


def test_a_tournament_with_divisions_can_be_deleted(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    division, _ = create_division_with_stage(
        party, tournament, admin_user, 'Day 1'
    )
    _, participant_ids = register_players(
        party, tournament, make_user, make_ticket_category, 2
    )
    assign(party, tournament, admin_user, participant_ids[0], division.id)

    assert tournament_lifecycle_service.delete_tournament(
        party.id, tournament.id, admin_user
    ).is_ok()

    assert members_of(division.id) == set()
    assert division_queries.get_divisions(tournament.id) == []


def test_divisions_manage_the_field(party, admin_user):
    tournament = create_tournament(party, admin_user)
    assert not field_membership.is_field_managed_by_extension(tournament.id)

    create_division(party, tournament, admin_user, 'Day 1')

    assert field_membership.is_field_managed_by_extension(tournament.id)
