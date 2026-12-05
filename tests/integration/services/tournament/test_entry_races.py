"""
A slot set by hand at the same time as its participant is dropped ends
like one of the two orders. The generation at the same time as
a participant enters is proven through the admin form
(`test_generation_races`), which writes before it reads the field.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    participant_admin_service,
    slot_assignment,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import (
    MatchState,
    ParticipantDisqualification,
    StageType,
)

from .race_helpers import errors, run_between
from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _register_with_tickets,
)


@pytest.fixture
def make_field(admin_app, party, admin_user, make_user, make_ticket_category):
    def _make_field(count):
        tournament = _create_solo_duel(
            party.id, admin_user, 'tournament-entry-race-', 'NS Entry Race'
        )
        stage = _create_stage(
            party.id,
            tournament.id,
            admin_user,
            StageType.single_elimination,
            'Main Bracket',
        )
        players = _make_users(make_user, 'NS_EnRace_', count)
        _register_with_tickets(
            party.id, tournament.id, players, make_ticket_category
        )
        return tournament, stage

    return _make_field


def _drawn_with_one_more(party, admin_user, make_user, make_ticket, make_field):
    """Four players drawn, a fifth one registered afterwards. Return the
    tournament, a match of the first round and the fifth player."""
    tournament, stage = make_field(4)
    matches = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    match = next(match for match in matches if match.round_no == 1)
    (fifth,) = _make_users(make_user, 'NS_EnRaceFifth_', 1)
    _register_with_tickets(party.id, tournament.id, [fifth], make_ticket)
    player_id = db.session.scalar(
        select(DbTournamentParticipant.id).filter_by(
            tournament_id=tournament.id, user_id=fifth.id
        )
    )
    return tournament, match, player_id


def _set_slot(party, tournament, match, participant_id, admin_user):
    return lambda: slot_assignment.set_match_slot_participant_by_admin(
        party.id,
        tournament.id,
        slot_assignment.MatchSlotAssignment(
            match_id=match.id,
            slot_no=1,
            participant_id=participant_id,
            comment='Set by hand',
        ),
        admin_user,
    )


def _drop(way, party, tournament, participant_id, admin_user):
    if way == 'remove':
        return lambda: participant_admin_service.remove_participant_by_admin(
            party.id,
            tournament.id,
            participant_id,
            admin_user,
            comment='Gone',
        )
    return lambda: participant_admin_service.disqualify_participant(
        party.id,
        tournament.id,
        participant_id,
        admin_user,
        ParticipantDisqualification(reason_code='rules', comment='Cheated'),
    )


@pytest.mark.parametrize('way', ['disqualify', 'remove'])
def test_a_slot_set_while_its_participant_is_dropped(
    admin_app,
    party,
    admin_user,
    make_user,
    make_ticket_category,
    make_field,
    way,
):
    """Either the slot is refused (dropped first), or the match
    of the slot goes to the admin review (set first) – a dropped
    participant never sits in a match nobody looks at."""
    tournament, match, player_id = _drawn_with_one_more(
        party, admin_user, make_user, make_ticket_category, make_field
    )

    # The participant is dropped right after the slot assignment has
    # checked it (without a lock: before the slot is written).
    outcomes = run_between(
        admin_app,
        _set_slot(party, tournament, match, player_id, admin_user),
        _drop(way, party, tournament, player_id, admin_user),
    )

    assert errors(outcomes) == []
    slot_outcome, drop_outcome = outcomes
    assert drop_outcome.ok
    db_match = db.session.get(DbTournamentMatch, match.id)
    if slot_outcome.ok:
        assert db_match.state == MatchState.needs_admin_review.value
    else:
        slot_participant_id = db.session.scalar(
            select(DbTournamentMatchSlot.participant_id).filter_by(
                match_id=match.id, slot_no=1
            )
        )
        assert slot_participant_id != player_id
