"""
The main stage after a knockout preliminary round that stops early is
drawn once, with those left, even when the last result of the round and
an admin who draws the main stage come at the same time, or when the
last two results do.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    generation_participants,
    match_generation,
    result_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentAuditLog,
    DbTournamentMatch,
)
from byceps.services.tournament.knockout_preliminary.planner_option import (
    STOP,
)

from .knockout_preliminary_helpers import (
    make_players,
    plan_knockout_tournament,
    play_preliminary,
    report,
    stage_participant_ids,
    start_preliminary,
)
from .race_helpers import errors, run_at_once, run_at_once_after


MAIN_SIZE = 8
PLAYER_COUNT = 12  # four matches, four byes; eight are left


def _stopped_round(party, admin_user, make_user, make_ticket_category, keep):
    setup = plan_knockout_tournament(
        party,
        admin_user,
        make_players(make_user, PLAYER_COUNT),
        make_ticket_category,
        main_size=MAIN_SIZE,
        mode=STOP,
    )
    start_preliminary(party, admin_user, setup)
    last_matches = play_preliminary(party, admin_user, setup, keep_last=keep)
    assert len(last_matches) == keep
    return setup, last_matches


def _assert_main_stage_drawn_once(party, setup):
    match_numbers = db.session.scalars(
        select(DbTournamentMatch.match_no).filter_by(stage_id=setup.main.id)
    ).all()
    assert match_numbers
    assert len(match_numbers) == len(set(match_numbers))
    generations = db.session.scalars(
        select(DbTournamentAuditLog.id).filter_by(
            object_id=setup.main.id, action='matches_generated'
        )
    ).all()
    assert len(generations) == 1
    qualifiers = generation_participants.get_stage_generation_participants(
        party.id, setup.tournament.id, setup.main.id
    ).unwrap()
    assert len(qualifiers) == MAIN_SIZE
    assert stage_participant_ids(party, setup, setup.main.id) == {
        qualifier.id for qualifier in qualifiers
    }


def test_last_result_and_drawing_the_main_stage_at_once(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    setup, (last_match,) = _stopped_round(
        party, admin_user, make_user, make_ticket_category, keep=1
    )

    outcomes = run_at_once(
        admin_app,
        [
            lambda: report(party, admin_user, setup, last_match),
            lambda: match_generation.generate_stage_matches(
                party.id, setup.tournament.id, setup.main.id, admin_user
            ),
        ],
    )

    assert not errors(outcomes)
    assert outcomes[0].ok
    db.session.expire_all()
    _assert_main_stage_drawn_once(party, setup)


def test_last_two_results_at_once(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    setup, last_matches = _stopped_round(
        party, admin_user, make_user, make_ticket_category, keep=2
    )

    outcomes = run_at_once_after(
        admin_app,
        [
            lambda match=match: report(party, admin_user, setup, match)
            for match in last_matches
        ],
        result_service,
        'is_stage_fully_completed',
    )

    assert not errors(outcomes)
    assert all(outcome.ok for outcome in outcomes)
    db.session.expire_all()
    _assert_main_stage_drawn_once(party, setup)
