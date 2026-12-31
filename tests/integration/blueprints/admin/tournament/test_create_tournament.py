"""
The page to create a tournament.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime

import pytest

from byceps.services.tournament import (
    tournament_category_service,
    tournament_queries,
    tournament_service,
)
from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
    RegistrationMode,
    StageType,
    TournamentMode,
    TournamentStatus,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from .conftest import ADMIN_BASE_URL


@pytest.fixture
def party(make_party, brand):
    party = make_party(brand)
    for title in ('Shooter', 'Racing'):
        tournament_category_service.create_tournament_category(
            party.id, title
        ).unwrap()
    return party


def _categories(party):
    return tournament_category_service.get_tournament_categories_for_party(
        party.id
    )


def _url(party) -> str:
    return f'{ADMIN_BASE_URL}/for_party/{party.id}/create'


def _post(client, party, **overrides):
    data = {
        'title': 'Rocket Cup',
        'game': 'Rocket League',
        'category_id': str(_categories(party)[0].id),
        'starts_at': '2026-12-05T18:00',
        'registration_mode': 'solo',
        'team_size': '2',
        'participant_limit': '',
        'structure_template': 'single_elimination',
        'slug': '',
    }
    data.update(overrides)
    return client.post(_url(party), data=data)


def _created(party, slug):
    return tournament_service.find_tournament_by_slug_for_party(party.id, slug)


def test_form_shows_the_presets(tourney_admin_client, party):
    response = tourney_admin_client.get(_url(party))

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    first_category = _categories(party)[0]
    assert f'<option selected value="{first_category.id}"' in body
    party_start = party.starts_at.strftime('%Y-%m-%d %H:%M:%S')
    assert f'value="{party_start}"' in body
    assert 'name="team_size"' in body
    assert '<option selected value="2">' in body
    assert '<input checked id="registration_mode-0"' in body
    assert 'value="single_elimination" checked' in body


def test_category_preset_is_the_one_of_the_newest_tournament(
    tourney_admin_client, tourney_admin, party
):
    racing = _categories(party)[1]
    tournament_service.create_tournament(
        party.id,
        'older',
        tourney_admin,
        TournamentFieldValues(
            title='Older',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
        category_id=racing.id,
    ).unwrap()

    body = tourney_admin_client.get(_url(party)).get_data(as_text=True)

    assert f'<option selected value="{racing.id}"' in body


def test_creates_a_draft_that_is_hidden_and_closed(tourney_admin_client, party):
    response = _post(tourney_admin_client, party, participant_limit='12')

    tournament = _created(party, 'rocket-cup')
    assert response.status_code == 302
    assert response.location.endswith(f'/tournaments/{tournament.id}')
    assert tournament.status == TournamentStatus.draft
    assert not tournament.visible_on_site
    assert not tournament.registration_open
    assert tournament.title == 'Rocket Cup'
    assert tournament.game == 'Rocket League'
    assert tournament.category_id == _categories(party)[0].id
    # entered in the user's time zone (Europe/Berlin), stored in UTC
    assert tournament.starts_at == datetime(2026, 12, 5, 17, 0)
    assert tournament.participant_limit == 12
    assert tournament.team_size == 1
    assert tournament.substitute_count == 0
    assert tournament.coin_cost == 0
    assert tournament.coin_refund_policy == CoinRefundPolicy.until_first_match
    assert tournament.coin_charge_mode == CoinChargeMode.captain_only


def test_a_new_tournament_is_at_the_first_step(tourney_admin_client, party):
    """Hidden and closed, a new draft is at "1. Draft", not at the
    registration."""
    _post(tourney_admin_client, party)
    tournament = _created(party, 'rocket-cup')

    response = tourney_admin_client.get(
        f'{ADMIN_BASE_URL}/for_party/{party.id}/tournaments/{tournament.id}'
    )

    body = response.get_data(as_text=True)
    assert 'is-current" aria-current="step">1. ' in body
    assert body.count('aria-current="step"') == 1


def test_team_tournament_keeps_the_team_size(tourney_admin_client, party):
    _post(
        tourney_admin_client,
        party,
        registration_mode='team',
        team_size='5',
        structure_template='ffa_knockout',
    )

    tournament = _created(party, 'rocket-cup')
    assert tournament.registration_mode == RegistrationMode.team
    assert tournament.team_size == 5
    assert tournament.mode == TournamentMode.ffa
    assert tournament.coin_charge_mode == CoinChargeMode.all_members


def test_solo_forces_team_size_one(tourney_admin_client, party):
    _post(tourney_admin_client, party, team_size='4')

    assert _created(party, 'rocket-cup').team_size == 1


def test_empty_places_mean_no_limit(tourney_admin_client, party):
    _post(tourney_admin_client, party)

    assert _created(party, 'rocket-cup').participant_limit is None


@pytest.mark.parametrize(
    ('overrides', 'error'),
    [
        ({'title': ''}, 'form-errors'),
        ({'participant_limit': '1'}, 'form-errors'),
        ({'participant_limit': 'many'}, 'form-errors'),
        ({'category_id': 'nope'}, 'form-errors'),
        ({'structure_template': 'chess'}, 'form-errors'),
        ({'slug': 'Not A Slug'}, 'form-errors'),
        (
            {'title': '!!!'},
            'Der Titel braucht Buchstaben oder Ziffern für die Adresse.',
        ),
    ],
)
def test_invalid_input_shows_the_form_again(
    tourney_admin_client, party, overrides, error
):
    response = _post(tourney_admin_client, party, **overrides)

    assert response.status_code == 200
    assert error in response.get_data(as_text=True)
    assert tournament_service.get_tournaments_for_party(party.id) == []


def test_slug_is_made_unique_with_a_counter(tourney_admin_client, party):
    for _ in range(3):
        assert _post(tourney_admin_client, party).status_code == 302

    slugs = {
        tournament.slug
        for tournament in tournament_service.get_tournaments_for_party(party.id)
    }
    assert slugs == {'rocket-cup', 'rocket-cup-2', 'rocket-cup-3'}


def test_entered_slug_is_used(tourney_admin_client, party):
    _post(tourney_admin_client, party, slug='rl-1on1')

    assert _created(party, 'rl-1on1') is not None


def test_taken_entered_slug_shows_the_form_again(tourney_admin_client, party):
    _post(tourney_admin_client, party, slug='rl-1on1')

    response = _post(tourney_admin_client, party, slug='rl-1on1')

    assert response.status_code == 200
    assert 'Dieser Slug wird bereits verwendet.' in response.get_data(
        as_text=True
    )


@pytest.mark.parametrize('method', ['GET', 'POST'])
def test_party_without_categories_is_sent_to_categories(
    tourney_admin_client, make_party, brand, method
):
    party = make_party(brand)

    response = tourney_admin_client.open(_url(party), method=method)

    assert response.status_code == 302
    assert response.location.endswith(f'/for_party/{party.id}/categories')


@pytest.mark.parametrize('method', ['GET', 'POST'])
def test_needs_manage_permission(tourney_viewer_client, party, method):
    response = tourney_viewer_client.open(_url(party), method=method)

    assert response.status_code == 403


@pytest.mark.parametrize('method', ['GET', 'POST'])
def test_unknown_party_is_not_found(tourney_admin_client, method):
    url = f'{ADMIN_BASE_URL}/for_party/no-such-party/create'

    assert tourney_admin_client.open(url, method=method).status_code == 404


@pytest.mark.parametrize(
    ('key', 'stage_types'),
    [
        ('single_elimination', [StageType.single_elimination]),
        ('double_elimination', [StageType.double_elimination]),
        (
            'groups_and_knockout',
            [StageType.round_robin_groups, StageType.single_elimination],
        ),
        ('swiss_and_knockout', [StageType.swiss, StageType.single_elimination]),
        ('league', [StageType.league]),
        ('swiss', [StageType.swiss]),
        ('flatout2', [StageType.ffa_flatout2_single_elimination]),
    ],
)
def test_format_creates_the_structure(
    tourney_admin_client, party, key, stage_types
):
    response = _post(
        tourney_admin_client,
        party,
        structure_template=key,
        participant_limit='12',
    )

    tournament = _created(party, 'rocket-cup')
    assert response.location.endswith(f'/tournaments/{tournament.id}')
    assert [stage.type for stage in _stages(tournament)] == stage_types


@pytest.mark.parametrize(
    'key', ['ffa_points', 'ffa_knockout', 'ffa_preliminary_and_final']
)
def test_format_that_needs_more_is_chosen_again_in_the_structure_tab(
    tourney_admin_client, pop_flashes, party, key
):
    """FFA points need the points per place, the FFA stage builder
    needs ready participants."""
    pop_flashes(tourney_admin_client)
    response = _post(tourney_admin_client, party, structure_template=key)

    tournament = _created(party, 'rocket-cup')
    assert tournament.mode == TournamentMode.ffa
    assert _stages(tournament) == []
    assert response.location.endswith(
        f'/tournaments/{tournament.id}?tab=stages&template={key}'
    )
    assert len(pop_flashes(tourney_admin_client)) == 2


def _stages(tournament):
    return tournament_queries.get_stages_for_tournament(
        tournament.party_id, tournament.id
    )
