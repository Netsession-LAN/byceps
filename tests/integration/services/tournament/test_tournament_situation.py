"""
What may be done in which situation of a tournament: after the end,
the settings, the participants (and the teams) and the stages are
frozen, and the refusal names the end; prizes may
be changed until it is canceled; stages are added in a draft only, and
an empty stage may still be changed while the tournament is running.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import func, select, update

from byceps.database import db
from byceps.services.tournament import (
    participant_admin_service,
    seed_service,
    stage_service,
    team_captain_service,
    tournament_prize_service,
    tournament_service,
)
from byceps.services.tournament.dbmodels import DbTournament, DbTournamentMatch
from byceps.services.tournament.models import (
    ParticipantDisqualification,
    ParticipantStatus,
    RuleTemplateBodyFormat,
    StageType,
    TournamentStatus,
)
from byceps.services.tournament.tournament_queries import (
    get_participants_for_tournament,
    get_stages_for_tournament,
)

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _create_team_duel,
    _field_values_of,
    _generate_matches,
    _give_tickets,
    _make_users,
    _publish,
    _register_with_tickets,
    _report_as_admin,
)


OVER = 'Abgeschlossene oder abgesagte Turniere lassen sich nicht ändern.'
ONLY_IN_DRAFT = 'Phasen lassen sich nur im Entwurf ändern.'
ENDED = [TournamentStatus.closed, TournamentStatus.canceled]


@pytest.fixture
def field(party, admin_user, make_user, make_ticket_category):
    """A solo duel with a single elimination stage and four players."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-situation-', 'NS Situation'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main Bracket',
    )
    players = _make_users(make_user, 'NS_Situation_', 4)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    return tournament, stage


def _set_status(tournament, status: TournamentStatus) -> None:
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament.id)
        .values(status=status.value)
    )
    db.session.commit()


def _first_participant(tournament):
    return get_participants_for_tournament(tournament.party_id, tournament.id)[
        0
    ]


def _stage(tournament, stage_id):
    stages = get_stages_for_tournament(tournament.party_id, tournament.id)
    return next(stage for stage in stages if stage.id == stage_id)


def _match_count(stage_id) -> int:
    return db.session.scalar(
        select(func.count())
        .select_from(DbTournamentMatch)
        .filter_by(stage_id=stage_id)
    )


@pytest.mark.parametrize('status', ENDED)
def test_settings_are_frozen_after_the_end(field, admin_user, status):
    tournament, _ = field
    _set_status(tournament, status)

    result = tournament_service.update_tournament(
        tournament.party_id,
        tournament.id,
        admin_user,
        _field_values_of(tournament, title='Renamed'),
    )

    assert result.unwrap_err() == OVER


def test_prizes_change_until_the_tournament_is_canceled(field):
    tournament, _ = field
    prize = tournament_prize_service.create_tournament_prize(
        tournament.id, 1, RuleTemplateBodyFormat.markdown, 'A cup'
    ).unwrap()

    _set_status(tournament, TournamentStatus.closed)
    assert tournament_prize_service.update_tournament_prize(
        prize.id, 1, RuleTemplateBodyFormat.markdown, 'A bigger cup'
    ).is_ok()

    _set_status(tournament, TournamentStatus.canceled)
    assert (
        tournament_prize_service.create_tournament_prize(
            tournament.id, 2, RuleTemplateBodyFormat.markdown, 'A medal'
        ).unwrap_err()
        == OVER
    )
    assert (
        tournament_prize_service.update_tournament_prize(
            prize.id, 1, RuleTemplateBodyFormat.markdown, 'No cup'
        ).unwrap_err()
        == OVER
    )
    assert (
        tournament_prize_service.delete_tournament_prize(prize.id).unwrap_err()
        == OVER
    )


@pytest.mark.parametrize('status', ENDED)
def test_participants_are_frozen_after_the_end(field, admin_user, status):
    tournament, _ = field
    participant = _first_participant(tournament)
    _set_status(tournament, status)
    party_id, tournament_id = tournament.party_id, tournament.id

    results = [
        participant_admin_service.remove_participant_by_admin(
            party_id, tournament_id, participant.id, admin_user, comment='x'
        ),
        participant_admin_service.disqualify_participant(
            party_id,
            tournament_id,
            participant.id,
            admin_user,
            ParticipantDisqualification(reason_code='other', comment='x'),
        ),
        participant_admin_service.set_participant_status(
            party_id,
            tournament_id,
            participant.id,
            ParticipantStatus.locked,
            admin_user,
        ),
        seed_service.set_participant_seed(
            party_id, tournament_id, participant.id, 1, admin_user
        ),
    ]

    assert [result.unwrap_err() for result in results] == [OVER] * 4
    assert _first_participant(tournament).status == participant.status


@pytest.mark.parametrize(
    'status', [TournamentStatus.live, *ENDED], ids=lambda s: s.name
)
def test_stages_are_added_in_draft_only(field, admin_user, status):
    tournament, _ = field
    _set_status(tournament, status)

    result = stage_service.create_stage(
        tournament.party_id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination, name='Late', settings={}
        ),
        admin_user,
    )

    assert result.unwrap_err() == ONLY_IN_DRAFT
    assert (
        len(get_stages_for_tournament(tournament.party_id, tournament.id)) == 1
    )


def _source_from(stage) -> dict:
    return {
        'participant_source_mode': 'stage_qualifiers',
        'qualifier_source_stage_ids': [str(stage.id)],
        'qualifier_top_n': 2,
    }


def _update(tournament, stage, admin_user, settings, *, source_only=False):
    return stage_service.update_stage(
        tournament.party_id,
        tournament.id,
        stage.id,
        stage_service.StageDetails(
            type=stage.type,
            name=stage.name,
            settings=settings,
            participant_source_only=source_only,
        ),
        admin_user,
    )


def _create_swiss_stage(tournament, admin_user):
    return _create_stage(
        tournament.party_id,
        tournament.id,
        admin_user,
        StageType.swiss,
        'Swiss',
        {'swiss_threshold': 2, 'round_count': 3},
    )


def test_an_empty_stage_changes_while_the_tournament_runs(field, admin_user):
    tournament, _ = field
    first = _create_swiss_stage(tournament, admin_user)
    second = _create_stage(
        tournament.party_id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Final',
    )
    _publish(tournament.party_id, tournament.id, admin_user)

    result = _update(
        tournament, second, admin_user, _source_from(first), source_only=True
    )

    assert result.is_ok()
    assert _stage(tournament, second.id).settings['qualifier_top_n'] == 2


def test_a_drawn_stage_does_not_change_while_the_tournament_runs(
    field, admin_user
):
    """Outside the draft."""
    tournament, stage = field
    _publish(tournament.party_id, tournament.id, admin_user)
    matches = _generate_matches(
        tournament.party_id, tournament.id, stage.id, admin_user
    )

    source_result = _update(
        tournament,
        stage,
        admin_user,
        {'participant_source_mode': 'tournament', 'round_count': 2},
        source_only=True,
    )
    assert source_result.unwrap_err() == (
        'Die Matches dieser Phase sind schon ausgelost. Setze die Phase '
        'zurück, um sie zu ändern.'
    )
    assert (
        _update(tournament, stage, admin_user, {}).unwrap_err() == ONLY_IN_DRAFT
    )

    first_match = min(
        matches, key=lambda match: (match.round_no, match.match_no)
    )
    assert _report_as_admin(
        tournament.party_id,
        tournament.id,
        first_match.id,
        admin_user,
        idempotency_key='situation-result',
        winner_slot=1,
        score={'display': '1:0', 'slots': {'1': 1, '2': 0}},
    ).is_ok()
    assert _update(tournament, stage, admin_user, {}).unwrap_err() == (
        'In dieser Phase gibt es schon gemeldete Ergebnisse. Setze die '
        'Phase zurück, um sie zu ändern.'
    )


def test_changing_the_source_of_a_drawn_stage_deletes_its_matches(
    field, admin_user
):
    """In the draft."""
    tournament, _ = field
    first = _create_swiss_stage(tournament, admin_user)
    second = _create_stage(
        tournament.party_id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Final',
    )
    _generate_matches(tournament.party_id, tournament.id, second.id, admin_user)
    assert _match_count(second.id) > 0

    result = _update(
        tournament, second, admin_user, _source_from(first), source_only=True
    )

    assert result.is_ok()
    assert _match_count(second.id) == 0


@pytest.mark.parametrize('status', ENDED)
def test_stages_do_not_change_after_the_end(field, admin_user, status):
    tournament, stage = field
    _set_status(tournament, status)

    assert _update(tournament, stage, admin_user, {}).unwrap_err() == OVER


@pytest.mark.parametrize('status', ENDED)
def test_a_team_is_not_managed_after_the_end(
    party, admin_user, make_user, make_ticket_category, status
):
    """The refusal names the end."""
    (captain,) = _make_users(make_user, 'NS_SituationCap_', 1)
    _give_tickets(party.id, [captain], make_ticket_category)
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-situation-team-',
        'NS Situation Team',
        team_size=2,
        substitute_count=0,
    )
    team = team_captain_service.create_team_for_captain(
        party.id, tournament.id, captain, 'Team Situation'
    ).unwrap()
    _set_status(tournament, status)

    result = team_captain_service.update_managed_team_for_captain(
        party.id,
        tournament.id,
        team.id,
        captain,
        team_captain_service.TeamUpdate(name='Team Renamed'),
    )

    assert result.unwrap_err() == OVER
