"""
The automatic draw of a stage filled with qualifiers at the same time
as another action: it runs under the exclusive lock of the tournament,
so the stage is drawn once, for the field as it is.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    match_generation,
    participant_admin_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentAuditLog,
    DbTournamentMatch,
    DbTournamentMatchSlot,
)
from byceps.services.tournament.models import MatchState
from byceps.services.tournament.qualifier_finals.auto_generation import (
    generate_if_sources_completed,
)

from .qualifier_finals_helpers import (
    complete_stage,
    drawn_participant_ids,
    make_qualifier_field,
    match_count,
    ready_matches_of,
    report_win,
    set_final_settings,
)
from .race_helpers import count_ok, errors, run_at_once


# Four qualifiers in a single elimination stage.
FOUR_PLAYER_MATCH_COUNT = 4


def _field(party, admin_user, make_user, make_ticket_category, **final):
    return make_qualifier_field(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        sizes=[4, 4],
        top_n=2,
        **final,
    )


def test_two_sources_completed_at_the_same_time(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    field = _field(
        party, admin_user, make_user, make_ticket_category, auto_generate=True
    )
    last_matches = []
    for source in field.sources:
        complete_stage(party, field.tournament, source.id, admin_user, keep=1)
        last_matches.append(
            ready_matches_of(party, field.tournament, source.id)
        )
    assert [len(matches) for matches in last_matches] == [1, 1]

    outcomes = run_at_once(
        admin_app,
        [
            lambda m=matches[0]: report_win(
                party, field.tournament, m.id, admin_user
            )
            for matches in last_matches
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    assert match_count(field.final.id) == FOUR_PLAYER_MATCH_COUNT


def _completed_field_to_draw(
    party, admin_user, make_user, make_ticket_category
):
    """Both sources completed; the switch only turned on afterwards."""
    field = _field(party, admin_user, make_user, make_ticket_category)
    for source in field.sources:
        complete_stage(party, field.tournament, source.id, admin_user)
    set_final_settings(field.final.id, auto_generate=True)
    return field


def test_automatic_draw_and_draw_by_hand(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    field = _completed_field_to_draw(
        party, admin_user, make_user, make_ticket_category
    )

    outcomes = run_at_once(
        admin_app,
        [
            lambda: generate_if_sources_completed(
                party.id, field.tournament.id, field.final.id, None
            ),
            lambda: match_generation.generate_stage_matches(
                party.id, field.tournament.id, field.final.id, admin_user
            ),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    assert match_count(field.final.id) == FOUR_PLAYER_MATCH_COUNT
    slot_count = len(
        db.session.scalars(
            select(DbTournamentMatchSlot.id)
            .join(
                DbTournamentMatch,
                DbTournamentMatchSlot.match_id == DbTournamentMatch.id,
            )
            .filter(DbTournamentMatch.stage_id == field.final.id)
            .filter(DbTournamentMatchSlot.participant_id.is_not(None))
        ).all()
    )
    assert slot_count == 4
    # The automatic draw does not draw over the draw by hand: either it
    # came first (and the admin drew again), or it found the stage drawn.
    actors = db.session.scalars(
        select(DbTournamentAuditLog.actor_user_id)
        .filter_by(object_id=field.final.id, action='matches_generated')
        .order_by(DbTournamentAuditLog.created_at, DbTournamentAuditLog.id)
    ).all()
    assert actors[-1] == admin_user.id
    assert len(actors) == (2 if outcomes[0].value.unwrap() else 1)


def test_automatic_draw_and_removal_of_a_qualifier(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    field = _completed_field_to_draw(
        party, admin_user, make_user, make_ticket_category
    )
    set_final_settings(field.final.id, fill_missing_with_byes=True)
    removed_id = field.participant_ids[0][0]  # won the first source

    outcomes = run_at_once(
        admin_app,
        [
            lambda: generate_if_sources_completed(
                party.id, field.tournament.id, field.final.id, None
            ),
            lambda: participant_admin_service.remove_participant_by_admin(
                party.id,
                field.tournament.id,
                removed_id,
                admin_user,
                comment='Cancelled',
            ),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    assert match_count(field.final.id) > 0
    if removed_id in drawn_participant_ids(field.final.id):
        # drawn first: the removal sends the match to the admin
        states = db.session.scalars(
            select(DbTournamentMatch.state)
            .join(
                DbTournamentMatchSlot,
                DbTournamentMatchSlot.match_id == DbTournamentMatch.id,
            )
            .filter(DbTournamentMatch.stage_id == field.final.id)
            .filter(DbTournamentMatchSlot.participant_id == removed_id)
        ).all()
        assert MatchState.needs_admin_review.value in states
