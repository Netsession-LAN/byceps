"""
The state of a match follows its slots and participants: a withdrawn
participant who moves on sends the match to admin review, a match held
for review keeps its state and reason when the opponent moves in, a
walkover needs an opponent that is settled, and after a result only
the matches fed by it are looked at for byes.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine

from byceps.database import db
from byceps.services.tournament import (
    match_advancement,
    match_queries,
    participant_admin_service,
    result_service,
)
from byceps.services.tournament.dbmodels import DbTournamentMatch
from byceps.services.tournament.engines.registry import find_stage_engine
from byceps.services.tournament.models import (
    MatchState,
    ParticipantDisqualification,
    StageType,
)

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _matches_with_slots,
    _publish,
    _register_with_tickets,
    _report_as_admin,
)


@pytest.fixture
def make_bracket(admin_app, party, admin_user, make_user, make_ticket_category):
    """Return a factory for a live solo duel with `count` players and
    its generated matches."""

    def _make_bracket(stage_type=StageType.single_elimination, count=4):
        tournament = _create_solo_duel(
            party.id, admin_user, 'state-calc-', 'NS State Calc'
        )
        stage = _create_stage(
            party.id, tournament.id, admin_user, stage_type, 'Main'
        )
        players = _make_users(make_user, 'NS_StateCalc_', count)
        _register_with_tickets(
            party.id, tournament.id, players, make_ticket_category
        )
        _publish(party.id, tournament.id, admin_user)
        _generate_matches(party.id, tournament.id, stage.id, admin_user)
        return tournament, stage

    return _make_bracket


def _matches(party, tournament):
    db.session.expire_all()
    matches, slots_by_match_id = _matches_with_slots(party.id, tournament.id)
    return sorted(matches, key=lambda m: (m.round_no, m.match_no)), (
        slots_by_match_id
    )


def _db_match(match_id) -> DbTournamentMatch:
    db.session.expire_all()
    return db.session.get(DbTournamentMatch, match_id)


def _participant_in_slot(slots_by_match_id, match, slot_no):
    return next(
        slot.participant_id
        for slot in slots_by_match_id[match.id]
        if slot.slot_no == slot_no
    )


def _disqualify(party, tournament, admin_user, participant_id):
    assert participant_admin_service.disqualify_participant(
        party.id,
        tournament.id,
        participant_id,
        admin_user,
        ParticipantDisqualification(reason_code='cheating', comment='Caught.'),
    ).is_ok()


def _admin_result(party, tournament, admin_user, match, winner_slot, key):
    result = _report_as_admin(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        idempotency_key=key,
        winner_slot=winner_slot,
        score={'display': '1:0'},
        admin_comment='Decided.',
    )
    assert result.is_ok(), result.unwrap_err()


def _move_disqualified_winner_into_final(party, tournament, admin_user):
    """Disqualify a semifinalist, then let an admin decide the semifinal
    for them: the withdrawn participant moves on into the final."""
    matches, slots_by_match_id = _matches(party, tournament)
    semifinal = matches[0]
    dropped_id = _participant_in_slot(slots_by_match_id, semifinal, 1)
    _disqualify(party, tournament, admin_user, dropped_id)
    _admin_result(party, tournament, admin_user, semifinal, 1, 'semi-1')
    return _match_of(party, tournament, dropped_id, other_than=semifinal)


def _match_of(party, tournament, participant_id, *, other_than):
    """Return the match the participant has moved on into."""
    matches, slots_by_match_id = _matches(party, tournament)
    return next(
        match
        for match in matches
        if match.id != other_than.id
        and any(
            slot.participant_id == participant_id
            for slot in slots_by_match_id[match.id]
        )
    )


def test_withdrawn_participant_moving_on_sends_the_match_to_review(
    party, admin_user, make_bracket
):
    tournament, _ = make_bracket()

    final = _move_disqualified_winner_into_final(party, tournament, admin_user)

    db_final = _db_match(final.id)
    assert db_final.state == MatchState.needs_admin_review.value
    assert db_final.dispute_reason_code == 'participant_dropped'


def test_match_in_review_keeps_state_and_reason_when_opponent_moves_in(
    party, admin_user, make_bracket
):
    tournament, _ = make_bracket()
    final = _move_disqualified_winner_into_final(party, tournament, admin_user)
    reason = _db_match(final.id).dispute_reason_code
    matches, _ = _matches(party, tournament)

    other_semifinal = next(
        match
        for match in matches
        if match.round_no == 1 and match.match_no == 2
    )
    _admin_result(party, tournament, admin_user, other_semifinal, 1, 'semi-2')

    db_final = _db_match(final.id)
    assert db_final.state == MatchState.needs_admin_review.value
    assert db_final.dispute_reason_code == reason
    assert reason is not None


def test_swiss_does_not_pair_a_withdrawn_participant(
    party, admin_user, make_bracket
):
    tournament, _ = make_bracket(StageType.swiss, 4)
    matches, slots_by_match_id = _matches(party, tournament)
    first, second = [m for m in matches if m.round_no == 1]
    _admin_result(party, tournament, admin_user, first, 1, 'swiss-1')
    loser_id = _participant_in_slot(slots_by_match_id, first, 2)
    _disqualify(party, tournament, admin_user, loser_id)

    _admin_result(party, tournament, admin_user, second, 1, 'swiss-2')

    matches, slots_by_match_id = _matches(party, tournament)
    later_participant_ids = {
        slot.participant_id
        for match in matches
        if match.round_no > 1
        for slot in slots_by_match_id[match.id]
    }
    assert loser_id not in later_participant_ids


def test_walkover_waits_for_an_opponent_from_an_open_match(
    party, admin_user, make_bracket
):
    tournament, _ = make_bracket()
    matches, slots_by_match_id = _matches(party, tournament)
    winner_id = _participant_in_slot(slots_by_match_id, matches[0], 1)
    _admin_result(party, tournament, admin_user, matches[0], 1, 'semi-1')
    final = _match_of(party, tournament, winner_id, other_than=matches[0])

    result = result_service.apply_walkover_result(
        party.id,
        tournament.id,
        final.id,
        admin_user,
        result_service.WalkoverSubmission(
            winner_slot=1, idempotency_key='final-walkover', comment='No-show.'
        ),
    )

    assert result.is_err()
    assert _db_match(final.id).state == MatchState.pending.value


@pytest.mark.parametrize(
    ('stage_type', 'count'),
    [
        (StageType.single_elimination, 5),
        (StageType.single_elimination, 11),
        (StageType.double_elimination, 5),
        (StageType.double_elimination, 7),
        (StageType.double_elimination, 12),
    ],
)
def test_after_each_result_no_bye_is_left_for_a_full_pass(
    party, admin_user, make_bracket, stage_type, count
):
    """A result looks only at the matches it feeds; a full pass over
    the stage afterwards finds no bye that was left behind."""
    tournament, stage = make_bracket(stage_type, count)
    engine = find_stage_engine(stage.type)
    for step in range(4 * count):
        ready = [
            match
            for match in _matches(party, tournament)[0]
            if match.state == MatchState.ready
        ]
        if not ready:
            break
        before = _states(party, tournament)
        _admin_result(
            party, tournament, admin_user, ready[-1], 1 + step % 2, f'r{step}'
        )
        after = _states(party, tournament)
        match_advancement.auto_advance_byes(tournament.id, stage, engine=engine)
        db.session.commit()
        assert _states(party, tournament) == after
        assert after != before


def _states(party, tournament) -> dict:
    db.session.expire_all()
    return {
        match.id: match.state
        for match in match_queries.get_matches_for_tournament(
            party.id, tournament.id
        )
    }


def test_a_league_result_does_not_look_at_every_open_match(
    party, admin_user, make_bracket
):
    """The statements of one result do not grow with the number of
    open matches of the stage (12 players: 66 matches, 36 players: 630)."""
    statement_counts = []
    for count in (12, 36):
        tournament, _ = make_bracket(StageType.league, count)
        match = _matches(party, tournament)[0][0]
        with _counting_statements() as statements:
            _admin_result(party, tournament, admin_user, match, 1, 'league')
        statement_counts.append(len(statements))

    small, large = statement_counts
    assert large <= small + 5, statement_counts


class _counting_statements:
    def __enter__(self) -> list[str]:
        self.statements: list[str] = []
        event.listen(Engine, 'before_cursor_execute', self._on_statement)
        return self.statements

    def __exit__(self, *exc_info) -> None:
        event.remove(Engine, 'before_cursor_execute', self._on_statement)

    def _on_statement(self, conn, cursor, statement, *args) -> None:
        self.statements.append(statement)
