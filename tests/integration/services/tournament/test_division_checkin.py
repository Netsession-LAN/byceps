"""
Divisions with a start and a check-in of their own, and changes of the
field while the tournament runs: only in divisions not drawn yet.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    checkin_service,
    match_generation,
    participant_admin_addition,
    tournament_lifecycle_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentParticipant,
)
from byceps.services.tournament.divisions import division_checkin
from byceps.services.tournament.field_changes import may_change_field
from byceps.services.tournament.models import CheckinState, StageType
from byceps.services.tournament.tournament_service import (
    find_tournament_for_party,
)

from .division_helpers import (
    assign,
    create_division_with_stage,
    create_tournament,
    drawn_in,
    register_players,
)
from .service_test_helpers import (
    _create_stage,
    _generate_matches,
    _give_tickets,
    _make_users,
)


def _window(open_offset_min, close_offset_min):
    now = datetime.utcnow()
    return {
        'checkin_open_at': now + timedelta(minutes=open_offset_min),
        'checkin_close_at': now + timedelta(minutes=close_offset_min),
    }


def _checkin_state(participant_id) -> str:
    db.session.expire_all()
    return db.session.scalar(
        select(DbTournamentParticipant.checkin_state).filter_by(
            id=participant_id
        )
    )


def _two_days(party, admin_user, make_user, make_ticket_category, **days):
    tournament = create_tournament(party, admin_user)
    first = create_division_with_stage(
        party, tournament, admin_user, 'Day 1', **days.get('first', {})
    )
    second = create_division_with_stage(
        party, tournament, admin_user, 'Day 2', **days.get('second', {})
    )
    players, participant_ids = register_players(
        party, tournament, make_user, make_ticket_category, 8
    )
    for index, participant_id in enumerate(participant_ids):
        division = first[0] if index < 4 else second[0]
        assign(party, tournament, admin_user, participant_id, division.id)
    return tournament, first, second, players, participant_ids


def test_each_division_has_its_own_checkin(
    party, admin_user, make_user, make_ticket_category
):
    tournament, first, _, players, participant_ids = _two_days(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        first=_window(-10, 30),
        second=_window(60 * 24, 60 * 25),
    )

    early = checkin_service.check_in(party.id, tournament.id, players[0])
    checkin_service.check_in(party.id, tournament.id, players[1])
    too_early = checkin_service.check_in(party.id, tournament.id, players[4])
    while_open = match_generation.generate_stage_matches(
        party.id, tournament.id, first[1].id, admin_user
    )

    assert early.is_ok()
    assert too_early.is_err()
    assert while_open.is_err()

    assert division_checkin.end_division_checkin_now(
        party.id, tournament.id, first[0].id, admin_user
    ).is_ok()
    assert division_checkin.count_division_checkins(first[0].id) == (2, 4)
    _generate_matches(party.id, tournament.id, first[1].id, admin_user)

    assert drawn_in(first[1].id) == set(participant_ids[:2])
    assert _checkin_state(participant_ids[2]) == CheckinState.missed.value
    assert _checkin_state(participant_ids[4]) == CheckinState.pending.value


def test_a_division_starts_at_its_own_time(
    party, admin_user, make_user, make_ticket_category
):
    starts_at = datetime(2027, 3, 6, 14, 0)
    tournament, first, _, _, _ = _two_days(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        first={'starts_at': starts_at},
    )

    match_generation.generate_stage_matches(
        party.id,
        tournament.id,
        first[1].id,
        admin_user,
        match_generation.StageMatchGenerationOptions(
            stage_settings_patch={'match_duration_minutes': 30}
        ),
    ).unwrap()

    first_round = db.session.scalars(
        select(DbTournamentMatch.scheduled_at).filter_by(
            stage_id=first[1].id, round_no=1
        )
    ).all()
    assert set(first_round) == {starts_at}


def test_the_field_changes_while_running_only_in_open_divisions(
    party, admin_user, make_user, make_ticket_category
):
    tournament, first, second, _, participant_ids = _two_days(
        party, admin_user, make_user, make_ticket_category
    )
    assert tournament_lifecycle_service.publish_tournament(
        party.id, tournament.id, admin_user
    ).is_ok()
    _generate_matches(party.id, tournament.id, first[1].id, admin_user)
    live = find_tournament_for_party(party.id, tournament.id)

    newcomer = _make_users(make_user, 'NS_DivLate_', 1)[0]
    _give_tickets(party.id, [newcomer], make_ticket_category)
    added = participant_admin_addition.add_user_participant_by_admin(
        party.id, tournament.id, newcomer, admin_user
    )
    newcomer_id = added.unwrap().id

    assert not may_change_field(live, participant_ids[0])
    assert may_change_field(live, participant_ids[4])
    assert assign(
        party, tournament, admin_user, newcomer_id, first[0].id
    ).is_err()
    assert assign(
        party, tournament, admin_user, newcomer_id, second[0].id
    ).is_ok()
    assert assign(
        party, tournament, admin_user, participant_ids[5], None
    ).is_ok()

    _generate_matches(party.id, tournament.id, second[1].id, admin_user)

    assert newcomer_id in drawn_in(second[1].id)
    assert participant_ids[5] not in drawn_in(second[1].id)
    assert not may_change_field(
        find_tournament_for_party(party.id, tournament.id)
    )


def test_without_divisions_the_field_is_closed_while_running(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    _create_stage(
        party.id, tournament.id, admin_user, StageType.single_elimination, 'SE'
    )
    register_players(party, tournament, make_user, make_ticket_category, 2)
    assert tournament_lifecycle_service.publish_tournament(
        party.id, tournament.id, admin_user
    ).is_ok()

    assert not may_change_field(
        find_tournament_for_party(party.id, tournament.id)
    )
