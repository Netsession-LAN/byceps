"""
The settings tab of a tournament: one form per section.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime
import re
from uuid import uuid4

import pytest
from werkzeug.datastructures import MultiDict

from byceps.services.tournament import (
    coin_service_settings,
    result_service,
    tournament_admin_service,
    tournament_lifecycle_service,
    tournament_queries,
)
from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
    RegistrationMode,
    TournamentMode,
)

from tests.helpers import generate_token, log_in_user


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']

SECTIONS = ['general', 'registration', 'checkin', 'advanced']

# Which situations allow saving the settings (`change_settings`): all
# before the end, none after it.
SAVE_ALLOWED = {
    'draft': True,
    'registration': True,
    'running': True,
    'completed': False,
    'canceled': False,
}

# One change per section, as sent by the form, and the stored result.
CHANGES = {
    'general': ({'title': 'Renamed Cup'}, ('title', 'Renamed Cup')),
    'registration': ({'participant_limit': '12'}, ('participant_limit', 12)),
    'checkin': (
        {
            'use_checkin': 'y',
            'checkin_open_at': '2026-12-05T17:00',
            'checkin_close_at': '2026-12-05T17:30',
        },
        ('checkin_open_at', datetime(2026, 12, 5, 16, 0)),
    ),
    'advanced': ({'visible_on_site': None}, ('visible_on_site', False)),
}


@pytest.fixture(scope='module')
def tourney_admin_client(make_client, page_app, make_admin):
    """An assigned tournament admin without `tournament.manage`."""
    admin = make_admin({'admin.access', 'tournament.view', 'tournament.admin'})
    log_in_user(admin.id)
    client = make_client(page_app, user_id=admin.id)
    client.admin = admin
    return client


@pytest.fixture(scope='module')
def situations(page_make_tourney, page_manager):
    def _make(**kwargs):
        return page_make_tourney(
            count=2, starts_at=datetime(2026, 12, 5, 18, 0), **kwargs
        )

    completed = _make()
    _play_and_close(completed, page_manager)
    canceled = _make(generate=False)
    tournament_lifecycle_service.cancel_tournament(
        canceled.party.id, canceled.tournament.id, page_manager
    ).unwrap()
    return {
        'draft': _make(publish=False, generate=False),
        'registration': _make(generate=False),
        'running': _make(),
        'completed': completed,
        'canceled': canceled,
    }


def _play_and_close(tourney, manager) -> None:
    (match,) = tourney.matches()
    result_service.report_result(
        tourney.party.id,
        tourney.tournament.id,
        match.id,
        result_service.ResultSubmission(
            actor_user_id=manager.id,
            idempotency_key=generate_token(),
            winner_slot=1,
            score={'display': '1:0'},
            actor_is_admin_or_referee=True,
            admin_comment='Decided.',
        ),
    ).unwrap()
    tournament_lifecycle_service.close_tournament(
        tourney.party.id, tourney.tournament.id, manager
    ).unwrap()


@pytest.fixture
def fresh(page_make_tourney):
    def _make(**kwargs):
        return page_make_tourney(
            count=0,
            publish=False,
            generate=False,
            starts_at=datetime(2026, 12, 5, 18, 0),
            **kwargs,
        )

    return _make


@pytest.fixture(scope='module')
def load_form(page_client, page_form_fields):
    """Return the fields of a section's form as the page shows them."""

    def _wrapper(tourney, section, **overrides):
        page = page_client.get(tourney.url + '?tab=settings')
        assert page.status_code == 200
        data = MultiDict(
            page_form_fields(
                page.get_data(as_text=True), f'/settings/{section}'
            )
        )
        for key, value in overrides.items():
            if value is None:
                data.poplist(key)
            elif isinstance(value, list):
                data.setlist(key, value)
            else:
                data.setlist(key, [value])
        return data

    return _wrapper


def _post(client, tourney, section, data):
    return client.post(f'{tourney.url}/settings/{section}', data=data)


def _section_actions(body: str) -> set[str]:
    return set(re.findall(r'action="[^"]*/settings/([a-z]+)"', body))


@pytest.mark.parametrize('situation', SAVE_ALLOWED)
@pytest.mark.parametrize('section', SECTIONS)
def test_save_section_per_situation(
    page_client, page_flashes, situations, load_form, situation, section
):
    tourney = situations[situation]
    overrides, (name, expected) = CHANGES[section]
    page = page_client.get(tourney.url + '?tab=settings')
    body = page.get_data(as_text=True)

    if not SAVE_ALLOWED[situation]:
        assert _section_actions(body) == set()
        response = _post(page_client, tourney, section, {'title': 'X'})
        assert response.status_code == 302
        assert response.location.endswith('?tab=settings')
        assert page_flashes(page_client)[0][0] == 'danger'
        return

    before = tourney.reload()
    response = _post(
        page_client, tourney, section, load_form(tourney, section, **overrides)
    )

    assert response.status_code == 302, response.get_data(as_text=True)
    assert response.location.endswith(f'?tab=settings#{section}')
    assert ('success', 'Einstellungen wurden gespeichert.') in page_flashes(
        page_client
    )
    after = tourney.reload()
    assert getattr(after, name) == expected
    _assert_only_changed(before, after, {name, 'checkin_close_at'})


def _assert_only_changed(before, after, names) -> None:
    for field_name in before.__dataclass_fields__:
        if field_name not in names:
            assert getattr(after, field_name) == getattr(before, field_name), (
                field_name
            )


@pytest.mark.parametrize('client_name', ['viewer', 'assigned admin'])
def test_without_manage_the_values_are_read_only(
    page_viewer_client, tourney_admin_client, situations, client_name
):
    tourney = situations['registration']
    client = page_viewer_client
    if client_name == 'assigned admin':
        client = tourney_admin_client
        tournament_admin_service.set_tournament_admin_user_ids(
            tourney.party.id,
            tourney.tournament.id,
            {client.admin.id},
            client.admin,
        ).unwrap()

    response = client.get(tourney.url + '?tab=settings')

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert _section_actions(body) == set()
    assert tourney.reload().title in body
    assert 'tournament-admin-settings-values' in body
    for section in SECTIONS:
        assert _post(client, tourney, section, {}).status_code == 403


def test_sections_of_a_solo_tournament(page_client, fresh):
    tourney = fresh()

    body = page_client.get(tourney.url + '?tab=settings').get_data(as_text=True)

    assert _section_actions(body) == set(SECTIONS)
    assert 'name="substitute_count"' not in body
    assert 'name="roster_lock_at"' not in body
    assert 'name="coin_charge_mode"' not in body


def test_sections_of_a_team_tournament_with_coins(page_client, fresh):
    tourney = fresh(
        registration_mode=RegistrationMode.team, team_size=3, substitute_count=0
    )
    coin_service_settings.configure_coin_settings(
        tourney.party.id,
        None,
        enabled=True,
        default_coin_amount=10,
        ticket_category_coin_amounts={},
    ).unwrap()
    try:
        body = page_client.get(tourney.url + '?tab=settings').get_data(
            as_text=True
        )
    finally:
        coin_service_settings.configure_coin_settings(
            tourney.party.id,
            None,
            enabled=False,
            default_coin_amount=10,
            ticket_category_coin_amounts={},
        ).unwrap()

    assert _section_actions(body) == {*SECTIONS, 'coins'}
    assert 'name="substitute_count"' in body
    assert 'name="roster_lock_at"' in body
    assert 'name="coin_charge_mode"' in body


def test_coins_section_saves_cost_refund_and_payer(
    page_client, page_party, fresh, load_form
):
    tourney = fresh(
        registration_mode=RegistrationMode.team, team_size=3, substitute_count=0
    )
    coin_service_settings.configure_coin_settings(
        page_party.id,
        None,
        enabled=True,
        default_coin_amount=10,
        ticket_category_coin_amounts={},
    ).unwrap()
    try:
        data = load_form(
            tourney,
            'coins',
            coin_cost='7',
            coin_refund_policy='until_start',
            coin_charge_mode='captain_only',
        )
        response = _post(page_client, tourney, 'coins', data)
    finally:
        coin_service_settings.configure_coin_settings(
            page_party.id,
            None,
            enabled=False,
            default_coin_amount=10,
            ticket_category_coin_amounts={},
        ).unwrap()

    assert response.status_code == 302
    tournament = tourney.reload()
    assert tournament.coin_cost == 7
    assert tournament.coin_refund_policy == CoinRefundPolicy.until_start
    assert tournament.coin_charge_mode == CoinChargeMode.captain_only


def test_coins_section_is_not_offered_without_coins(page_client, fresh):
    tourney = fresh()

    response = _post(page_client, tourney, 'coins', {'coin_cost': '3'})

    assert response.status_code == 404


def test_unknown_section_is_not_found(page_client, fresh):
    assert _post(page_client, fresh(), 'colors', {}).status_code == 404


def test_unknown_tournament_is_not_found(page_client, page_party):
    url = (
        'http://admin.acmecon.test/tournaments'
        f'/for_party/{page_party.id}/tournaments/{uuid4()}/settings/general'
    )

    assert page_client.post(url, data={}).status_code == 404


def test_saving_unchanged_sections_keeps_every_value(
    page_client, fresh, load_form
):
    tourney = fresh(
        registration_mode=RegistrationMode.team,
        team_size=4,
        substitute_count=1,
        participant_limit=16,
        registration_deadline=datetime(2026, 12, 5, 16, 0),
        roster_lock_at=datetime(2026, 12, 5, 16, 30),
        checkin_open_at=datetime(2026, 12, 5, 16, 45),
        checkin_close_at=datetime(2026, 12, 5, 17, 15),
        game='Quake',
        subtitle='Finals',
    )
    before = tourney.reload()

    for _ in range(2):
        for section in SECTIONS:
            data = load_form(tourney, section)
            response = _post(page_client, tourney, section, data)
            assert response.status_code == 302, section

    _assert_only_changed(before, tourney.reload(), set())


def test_checkin_switched_off_clears_both_times(page_client, fresh, load_form):
    tourney = fresh(
        checkin_open_at=datetime(2026, 12, 5, 16, 0),
        checkin_close_at=datetime(2026, 12, 5, 17, 0),
    )
    # check-in is shown as switched on
    assert load_form(tourney, 'checkin').get('use_checkin') == 'y'

    _post(
        page_client,
        tourney,
        'checkin',
        load_form(tourney, 'checkin', use_checkin=None),
    )

    tournament = tourney.reload()
    assert tournament.checkin_open_at is None
    assert tournament.checkin_close_at is None


def test_erroneous_section_is_shown_again_and_nothing_changes(
    page_client, fresh, load_form
):
    tourney = fresh()
    before = tourney.reload()
    data = load_form(tourney, 'general', title='')

    response = _post(page_client, tourney, 'general', data)

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert 'form-errors' in body
    # the other sections show the stored values
    assert _section_actions(body) == set(SECTIONS)
    _assert_only_changed(before, tourney.reload(), set())


@pytest.mark.parametrize(
    ('section', 'overrides', 'error'),
    [
        (
            'general',
            {'starts_at': '2026-12-05T16:00'},
            'Der Anmeldeschluss darf nicht nach dem Start liegen.',
        ),
        (
            'registration',
            {'registration_deadline': '2026-12-05T19:01'},
            'Der Anmeldeschluss darf nicht nach dem Start liegen.',
        ),
        (
            'checkin',
            {
                'use_checkin': 'y',
                'checkin_open_at': '2026-12-05T18:30',
                'checkin_close_at': '2026-12-05T19:30',
            },
            'Der Check-in darf nicht nach dem Start des Turniers enden.',
        ),
    ],
)
def test_times_are_checked_against_the_other_sections(
    page_client, fresh, load_form, section, overrides, error
):
    tourney = fresh(registration_deadline=datetime(2026, 12, 5, 16, 30))
    before = tourney.reload()

    response = _post(
        page_client, tourney, section, load_form(tourney, section, **overrides)
    )

    assert response.status_code == 200
    assert error in response.get_data(as_text=True)
    _assert_only_changed(before, tourney.reload(), set())


@pytest.mark.parametrize(
    ('overrides', 'error'),
    [
        (
            {'roster_lock_at': '2026-12-05T19:01'},
            'Die Kader-Sperre darf nicht nach dem Start liegen.',
        ),
        (
            {'roster_lock_at': '2026-12-05T17:00'},
            'Die Kader-Sperre darf nicht vor dem Anmeldeschluss liegen.',
        ),
    ],
)
def test_roster_lock_must_lie_between_deadline_and_start(
    page_client, fresh, load_form, overrides, error
):
    tourney = fresh(
        registration_mode=RegistrationMode.team,
        team_size=2,
        substitute_count=0,
        registration_deadline=datetime(2026, 12, 5, 16, 30),
    )

    response = _post(
        page_client,
        tourney,
        'advanced',
        load_form(tourney, 'advanced', **overrides),
    )

    assert response.status_code == 200
    assert error in response.get_data(as_text=True)
    assert tourney.reload().roster_lock_at is None


def test_changing_the_mode_drops_the_stages(
    page_client, page_flashes, fresh, load_form
):
    tourney = fresh()

    _post(
        page_client,
        tourney,
        'advanced',
        load_form(tourney, 'advanced', mode=TournamentMode.ffa.value),
    )

    flashes = page_flashes(page_client)
    assert (
        'success',
        'Modus geändert, alte Phasen wurden gelöscht.',
    ) in flashes
    assert tourney.reload().mode == TournamentMode.ffa
    assert (
        tournament_queries.get_stages_for_tournament(
            tourney.party.id, tourney.tournament.id
        )
        == []
    )


def test_mode_of_running_tournament_cannot_change(
    page_client, situations, load_form
):
    tourney = situations['running']

    response = _post(
        page_client,
        tourney,
        'advanced',
        load_form(tourney, 'advanced', mode=TournamentMode.ffa.value),
    )

    assert response.status_code == 200
    assert 'Der Turniermodus lässt sich nur im Entwurf ändern.' in (
        response.get_data(as_text=True)
    )
    assert tourney.reload().mode == TournamentMode.duel


def test_changing_the_registration_mode(
    page_client, page_flashes, fresh, load_form
):
    tourney = fresh()
    data = load_form(
        tourney, 'registration', registration_mode='team', team_size='3'
    )

    _post(page_client, tourney, 'registration', data)

    assert ('success', 'Anmeldemodus wurde geändert.') in page_flashes(
        page_client
    )
    tournament = tourney.reload()
    assert tournament.registration_mode == RegistrationMode.team
    assert tournament.team_size == 3


def test_solo_forces_team_size_one(page_client, fresh, load_form):
    tourney = fresh(
        registration_mode=RegistrationMode.team, team_size=3, substitute_count=0
    )

    _post(
        page_client,
        tourney,
        'registration',
        load_form(tourney, 'registration', registration_mode='solo'),
    )

    assert tourney.reload().team_size == 1


def test_admins_are_saved(page_client, fresh, load_form, make_admin):
    admin = make_admin({'tournament.admin'})
    log_in_user(admin.id)
    tourney = fresh()

    _post(
        page_client,
        tourney,
        'advanced',
        load_form(tourney, 'advanced', admin_user_ids=[str(admin.id)]),
    )

    assert tournament_admin_service.get_tournament_admin_user_ids(
        tourney.tournament.id
    ) == {admin.id}
    page = page_client.get(tourney.url + '?tab=settings').get_data(as_text=True)
    assert re.search(
        rf'value="{admin.id}"\s+data-label="[^"]*"\s+checked', page
    )


def test_sponsored_tournament_needs_a_sponsor_logo(
    page_client, fresh, load_form
):
    tourney = fresh()

    response = _post(
        page_client,
        tourney,
        'advanced',
        load_form(tourney, 'advanced', is_sponsored='y'),
    )

    assert response.status_code == 200
    assert 'Bitte ein Sponsor-Logo auswählen.' in response.get_data(
        as_text=True
    )
    assert not tourney.reload().is_sponsored


def test_times_are_shown_in_the_user_time_zone(page_client, fresh):
    tourney = fresh()

    body = page_client.get(tourney.url + '?tab=settings').get_data(as_text=True)

    # stored 18:00 UTC, shown in Europe/Berlin (UTC+1 in December)
    assert 'value="2026-12-05 19:00:00"' in body
