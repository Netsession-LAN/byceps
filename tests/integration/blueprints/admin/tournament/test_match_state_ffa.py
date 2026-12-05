"""
Match states and walkovers of free-for-all and FlatOut 2 matches: a
race with free places is ready again after its result is deleted, a
walkover is not offered in free-for-all, and a played race of the
following FlatOut 2 stage keeps the result of the race it came from,
and a race with a result gets no new host.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime

import pytest

from byceps.database import db
from byceps.services.tournament import double_grand_final
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchResult,
    DbTournamentStage,
)
from byceps.services.tournament.flatout2 import (
    FLATOUT2_TRACK_CHOICES_BY_MODE,
    FLATOUT2_VEHICLE_CHOICES_BY_MODE,
    flatout2_round_has_successor,
)
from byceps.services.tournament.models import (
    MatchState,
    StageStatus,
    StageType,
    TournamentMode,
)
from byceps.util.uuid import generate_uuid7


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']


def _post(client, url, data=None):
    response = client.post(url, data=data or {})
    assert response.status_code == 302
    return response


def _result(match):
    db.session.expire_all()
    return double_grand_final.get_match_results({match.id}).get(match.id)


def _stored_state(match) -> str:
    db.session.expire_all()
    return db.session.get(DbTournamentMatch, match.id).state


def _generation_data(participants):
    data = {
        'round_starts_at_round_1': '',
        'flatout2_match_count_round_1': '1',
        'flatout2_race_count_round_1': '1',
        'flatout2_mode_round_1_race_1': 'single_race',
        'flatout2_track_round_1_race_1': FLATOUT2_TRACK_CHOICES_BY_MODE[
            'single_race'
        ][0],
        'flatout2_vehicle_round_1_race_1': FLATOUT2_VEHICLE_CHOICES_BY_MODE[
            'single_race'
        ][0],
    }
    for slot_no, participant in enumerate(participants, start=1):
        key = f'flatout2_participant_round_1_match_1_slot_{slot_no}'
        data[key] = str(participant.id)
    return data


@pytest.fixture
def race(page_make_tourney, page_client, page_flashes):
    """A FlatOut 2 race of three players in a race for eight."""
    tourney = page_make_tourney(
        StageType.ffa_flatout2_single_elimination,
        3,
        mode=TournamentMode.ffa,
        settings={'max_players_per_match': 8},
        generate=False,
    )
    response = page_client.post(
        tourney.url + f'/stages/{tourney.stage.id}/generate',
        data=_generation_data(tourney.participants()),
    )
    assert response.status_code == 302, page_flashes(page_client)
    page_flashes(page_client)
    return tourney


def _report_race(page_client, race, match):
    slots = [slot for slot in race.slots(match) if slot.participant_id]
    data = {
        f'points_slot_{slot.slot_no}': value
        for slot, value in zip(slots, ['20', '35', '10'], strict=True)
    }
    _post(page_client, race.url + f'/matches/{match.id}/result', data)


def test_race_with_free_places_is_ready_after_deleting_its_result(
    page_client, page_assert_flash, race
):
    (match,) = race.matches()
    assert any(slot.participant_id is None for slot in race.slots(match))
    _report_race(page_client, race, match)
    page_assert_flash(page_client, 'success', 'Ergebnis wurde gespeichert.')

    _post(page_client, race.url + f'/matches/{match.id}/result/delete')

    page_assert_flash(page_client, 'success', 'Ergebnis wurde gelöscht.')
    assert _result(match) is None
    assert _stored_state(match) == MatchState.ready.value


def test_no_walkover_in_free_for_all(page_client, page_assert_flash, race):
    (match,) = race.matches()

    _post(
        page_client,
        race.url + f'/matches/{match.id}/walkover',
        {'winner_slot': '1', 'comment': 'No-show.'},
    )

    page_assert_flash(
        page_client,
        'danger',
        'Kampflose Siege gibt es in Free-for-all-Matches nicht.',
    )
    assert _result(match) is None


def _played_following_race(race, match):
    """A second FlatOut 2 stage fed by the first one, with a race that
    has a result (written directly: only the link and the result
    matter here)."""
    now = datetime.utcnow()
    db_stage = DbTournamentStage(
        generate_uuid7(),
        race.tournament.id,
        2,
        StageType.ffa_flatout2_single_elimination,
        'Final',
        now,
        status=StageStatus.live,
        settings_json={'qualifier_source_stage_ids': [str(race.stage.id)]},
    )
    db.session.add(db_stage)
    db.session.flush()
    db_match = DbTournamentMatch(
        generate_uuid7(),
        race.tournament.id,
        db_stage.id,
        1,
        1,
        now,
        state=MatchState.completed,
    )
    db.session.add(db_match)
    db.session.flush()
    db.session.add(
        DbTournamentMatchResult(
            generate_uuid7(),
            db_match.id,
            now,
            winner_slot=1,
            score_json={},
            ranking_json={},
            submitted_by_user_id=match_reporter_id(match),
        )
    )
    db.session.commit()


def match_reporter_id(match):
    db.session.expire_all()
    return (
        db.session.query(DbTournamentMatchResult)
        .filter_by(match_id=match.id)
        .one()
        .submitted_by_user_id
    )


@pytest.mark.parametrize('action', ['delete', 'correct'])
def test_played_following_flatout2_stage_keeps_the_result(
    page_client, page_assert_flash, page_flashes, race, action
):
    (match,) = race.matches()
    _report_race(page_client, race, match)
    page_assert_flash(page_client, 'success', 'Ergebnis wurde gespeichert.')
    before = _result(match)
    _played_following_race(race, match)

    if action == 'delete':
        _post(page_client, race.url + f'/matches/{match.id}/result/delete')
    else:
        slots = [slot for slot in race.slots(match) if slot.participant_id]
        data = {
            f'points_slot_{slot.slot_no}': value
            for slot, value in zip(slots, ['40', '10', '5'], strict=True)
        }
        data['comment'] = 'Corrected.'
        _post(page_client, race.url + f'/matches/{match.id}/result', data)

    assert [category for category, _ in page_flashes(page_client)] == ['danger']
    after = _result(match)
    assert after is not None
    assert after.ranking == before.ranking


def test_no_host_for_a_race_with_a_result(page_client, page_assert_flash, race):
    (match,) = race.matches()
    _report_race(page_client, race, match)
    page_assert_flash(page_client, 'success', 'Ergebnis wurde gespeichert.')
    host = next(slot for slot in race.slots(match) if slot.participant_id)

    _post(
        page_client,
        race.url + f'/matches/{match.id}/host',
        {'host_participant_id': str(host.participant_id)},
    )

    page_assert_flash(
        page_client,
        'danger',
        'Das Match hat schon ein Ergebnis. Zum Ändern das Ergebnis korrigieren.',
    )


def test_a_single_flatout2_round_is_the_final(race):
    """Nobody qualifies for a next round from the final."""
    db.session.expire_all()
    db_stage = db.session.get(DbTournamentStage, race.stage.id)

    assert not flatout2_round_has_successor(db_stage.settings_json or {}, 1)
