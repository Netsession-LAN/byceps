"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime

from byceps.services.tournament import (
    match_queries,
    registration_service,
    registration_validation,
    stage_service,
    tournament_queries,
    tournament_service,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from .service_test_helpers import (
    _assign_party_ticket_to_user,
    _create_solo_duel,
    _create_stage,
    _field_values_of,
    _generate_matches,
    _register_with_tickets,
)

from tests.helpers import generate_token


def test_team_tournament_requires_team_size(admin_app, party, admin_user):
    create_result = tournament_service.create_tournament(
        party.id,
        'tournament-team-size-required-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Team Size Required',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.team_captain_managed,
        ),
    )

    assert create_result.is_err()


def test_solo_tournament_forces_team_size_to_one(admin_app, party, admin_user):
    create_result = tournament_service.create_tournament(
        party.id,
        'tournament-solo-team-size-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Solo Team Size',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
            team_size=7,
            substitute_count=0,
        ),
    )
    assert create_result.is_ok()
    tournament = create_result.unwrap()
    assert tournament.team_size == 1


def test_ffa_tournament_allows_team_only_registration_modes(
    admin_app, party, admin_user
):
    create_result = tournament_service.create_tournament(
        party.id,
        'tournament-ffa-team-only-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS FFA Team Only',
            mode=TournamentMode.ffa,
            registration_mode=RegistrationMode.team_captain_managed,
            team_size=5,
            substitute_count=0,
        ),
    )

    assert create_result.is_ok()


def test_stage_type_must_match_tournament_mode(admin_app, party, admin_user):
    duel_tournament_result = tournament_service.create_tournament(
        party.id,
        'tournament-stage-mode-duel-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Stage Mode Duel',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    )
    assert duel_tournament_result.is_ok()
    duel_tournament = duel_tournament_result.unwrap()

    incompatible_ffa_stage_result = stage_service.create_stage(
        party.id,
        duel_tournament.id,
        stage_service.StageDetails(
            type=StageType.ffa_simple, name='Invalid FFA Stage', settings={}
        ),
        admin_user,
    )
    assert incompatible_ffa_stage_result.is_err()

    ffa_tournament_result = tournament_service.create_tournament(
        party.id,
        'tournament-stage-mode-ffa-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Stage Mode FFA',
            mode=TournamentMode.ffa,
            registration_mode=RegistrationMode.solo,
        ),
    )
    assert ffa_tournament_result.is_ok()
    ffa_tournament = ffa_tournament_result.unwrap()

    incompatible_duel_stage_result = stage_service.create_stage(
        party.id,
        ffa_tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination,
            name='Invalid Duel Stage',
            settings={},
        ),
        admin_user,
    )
    assert incompatible_duel_stage_result.is_err()


def test_stage_type_compatibility_matrix_for_registration_mode():
    assert (
        registration_validation.is_stage_type_compatible_with_registration_mode(
            StageType.single_elimination,
            RegistrationMode.solo,
        )
    )
    assert (
        registration_validation.is_stage_type_compatible_with_registration_mode(
            StageType.single_elimination,
            RegistrationMode.team_captain_managed,
        )
    )
    assert (
        registration_validation.is_stage_type_compatible_with_registration_mode(
            StageType.ffa_simple,
            RegistrationMode.solo,
        )
    )
    assert (
        registration_validation.is_stage_type_compatible_with_registration_mode(
            StageType.ffa_simple,
            RegistrationMode.team_preformed_only,
        )
    )


def test_mode_change_deletes_existing_stages(admin_app, party, admin_user):
    create_result = tournament_service.create_tournament(
        party.id,
        'tournament-mode-switch-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Mode Switch',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    )
    assert create_result.is_ok()
    tournament = create_result.unwrap()

    stage_a_result = stage_service.create_stage(
        party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination, name='Stage A', settings={}
        ),
        admin_user,
    )
    assert stage_a_result.is_ok()
    stage_b_result = stage_service.create_stage(
        party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.swiss, name='Stage B', settings={'round_count': 3}
        ),
        admin_user,
    )
    assert stage_b_result.is_ok()

    update_result = tournament_service.update_tournament(
        party.id,
        tournament.id,
        admin_user,
        _field_values_of(
            tournament,
            mode=TournamentMode.ffa,
        ),
    )
    assert update_result.is_ok()
    assert update_result.unwrap().mode == TournamentMode.ffa

    stages_after_update = tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    )
    assert not stages_after_update


def test_registration_mode_can_be_changed_in_draft_without_active_participants(
    admin_app, party, admin_user
):
    create_result = tournament_service.create_tournament(
        party.id,
        'tournament-reg-mode-switch-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Registration Mode Switch',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    )
    assert create_result.is_ok()
    tournament = create_result.unwrap()

    update_result = tournament_service.update_tournament(
        party.id,
        tournament.id,
        admin_user,
        _field_values_of(
            tournament,
            registration_mode=RegistrationMode.team_captain_managed,
            team_size=5,
            substitute_count=0,
        ),
    )
    assert update_result.is_ok()
    assert (
        update_result.unwrap().registration_mode
        == RegistrationMode.team_captain_managed
    )


def test_registration_mode_change_is_blocked_with_active_participants(
    admin_app, party, admin_user, user, make_ticket_category
):
    create_result = tournament_service.create_tournament(
        party.id,
        'tournament-reg-mode-block-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Registration Mode Block',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    )
    assert create_result.is_ok()
    tournament = create_result.unwrap()

    _assign_party_ticket_to_user(party.id, user, make_ticket_category)
    assert registration_service.register_user(
        party.id, tournament.id, user
    ).is_ok()

    update_result = tournament_service.update_tournament(
        party.id,
        tournament.id,
        admin_user,
        _field_values_of(
            tournament,
            registration_mode=RegistrationMode.team_captain_managed,
            team_size=5,
            substitute_count=0,
        ),
    )
    assert update_result.is_err()
    assert 'keine aktiven teilnehmer' in update_result.unwrap_err().lower()


def test_admin_can_update_and_delete_stage(admin_app, party, admin_user):
    tournament = _create_solo_duel(
        party.id,
        admin_user,
        'tournament-stage-edit-delete-',
        'NS Stage Edit/Delete',
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Original Stage',
        {'round_count': 1},
    )

    update_stage_result = stage_service.update_stage(
        party.id,
        tournament.id,
        stage.id,
        stage_service.StageDetails(
            type=StageType.swiss,
            name='Updated Stage',
            settings={'round_count': 4},
        ),
        admin_user,
    )
    assert update_stage_result.is_ok()
    updated_stage = update_stage_result.unwrap()
    assert updated_stage.type == StageType.swiss
    assert updated_stage.name == 'Updated Stage'
    assert updated_stage.settings.get('round_count') == 4

    delete_stage_result = stage_service.delete_stage(
        party.id,
        tournament.id,
        stage.id,
        admin_user,
    )
    assert delete_stage_result.is_ok()
    remaining_stages = tournament_queries.get_stages_for_tournament(
        party.id,
        tournament.id,
    )
    assert not remaining_stages


def test_deleting_stage_renumbers_remaining_stages_without_unique_conflict(
    admin_app, party, admin_user
):
    create_result = tournament_service.create_tournament(
        party.id,
        'tournament-stage-delete-renumber-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Stage Delete Renumber',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    )
    assert create_result.is_ok()
    tournament = create_result.unwrap()

    created_stages = []
    for index in range(1, 10):
        stage_result = stage_service.create_stage(
            party.id,
            tournament.id,
            stage_service.StageDetails(
                type=StageType.single_elimination,
                name=f'Stage {index}',
                settings={'round_count': 1},
            ),
            admin_user,
        )
        assert stage_result.is_ok()
        created_stages.append(stage_result.unwrap())

    delete_stage_result = stage_service.delete_stage(
        party.id,
        tournament.id,
        created_stages[0].id,
        admin_user,
    )
    assert delete_stage_result.is_ok()

    remaining_stages = tournament_queries.get_stages_for_tournament(
        party.id,
        tournament.id,
    )
    assert [stage.order_no for stage in remaining_stages] == list(range(1, 9))
    assert [stage.name for stage in remaining_stages] == [
        f'Stage {index}' for index in range(2, 10)
    ]


def test_stage_scheduling_uses_stage_timing_settings(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    challenger_a = make_user('NS_ScheduleA_' + generate_token())
    challenger_b = make_user('NS_ScheduleB_' + generate_token())
    challenger_c = make_user('NS_ScheduleC_' + generate_token())

    starts_at = datetime(2026, 1, 10, 12, 0, 0)
    tournament = _create_solo_duel(
        party.id,
        admin_user,
        'tournament-schedule-',
        'NS Schedule Demo',
        starts_at=starts_at,
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Timed Stage',
        {
            'match_duration_minutes': 30,
            'max_matches_per_round': 1,
            'break_between_rounds_minutes': 15,
        },
    )

    _register_with_tickets(
        party.id,
        tournament.id,
        [user, challenger_a, challenger_b, challenger_c],
        make_ticket_category,
    )

    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    matches = match_queries.get_matches_for_tournament(party.id, tournament.id)
    assert len(matches) == 4

    def match_at(round_no, match_no):
        return next(
            match
            for match in matches
            if match.round_no == round_no and match.match_no == match_no
        )

    round1_match1 = match_at(1, 1)
    round1_match2 = match_at(1, 2)
    round2_match1 = match_at(2, 3)
    round2_match2 = match_at(2, 4)

    assert round1_match1.scheduled_at == starts_at
    assert round1_match2.scheduled_at == datetime(2026, 1, 10, 12, 30, 0)
    assert round2_match1.scheduled_at == datetime(2026, 1, 10, 13, 15, 0)
    assert round2_match2.scheduled_at == datetime(2026, 1, 10, 13, 45, 0)
