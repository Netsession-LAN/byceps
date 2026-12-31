"""
The create page plus the settings sections store the same tournaments
the former creation wizard stored.

`data/created_tournaments.json` holds what the wizard stored for every
combination of registration mode, mode, coins and check-in (recorded
once with the wizard, times in UTC).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from functools import partial
from itertools import product
import json
from pathlib import Path

import pytest
from sqlalchemy import select
from werkzeug.datastructures import MultiDict

from byceps.database import db
from byceps.services.tournament import (
    coin_service_settings,
    tournament_category_service,
)
from byceps.services.tournament.dbmodels.tournament import DbTournament


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']

EXPECTED = json.loads(
    (Path(__file__).parent / 'data' / 'created_tournaments.json').read_text(
        encoding='utf-8'
    )
)
# the formats with the mode the wizard asked for
FORMATS = {'duel': 'single_elimination', 'ffa': 'ffa_knockout'}
SKIP = {'id', 'slug', 'party_id', 'category_id', 'created_at', 'updated_at'}
ADMIN = 'http://admin.acmecon.test/tournaments'
CASES = [
    (registration_mode, mode, coins, checkin)
    for registration_mode, mode, coins, checkin in product(
        ('solo', 'team'), ('duel', 'ffa'), (False, True), (False, True)
    )
]


def _key(registration_mode, mode, coins, checkin) -> str:
    return '-'.join(
        [
            registration_mode,
            mode,
            'coins' if coins else 'nocoins',
            'checkin' if checkin else 'nocheckin',
        ]
    )


@pytest.fixture(scope='module')
def party(make_party, brand):
    party = make_party(brand)
    tournament_category_service.create_tournament_category(
        party.id, 'Main'
    ).unwrap()
    coin_service_settings.configure_coin_settings(
        party.id,
        None,
        enabled=True,
        default_coin_amount=10,
        ticket_category_coin_amounts={},
    ).unwrap()
    return party


def _stored_row(party_id, slug) -> dict:
    db.session.expire_all()
    db_tournament = db.session.execute(
        select(DbTournament).filter_by(party_id=party_id, slug=slug)
    ).scalar_one()
    row = {}
    for column in DbTournament.__table__.columns:
        if column.key in SKIP:
            continue
        value = getattr(db_tournament, column.key)
        row[column.key] = (
            value.isoformat() if hasattr(value, 'isoformat') else value
        )
    return row


def _save(client, page_form_fields, url, section, values) -> None:
    page = client.get(url + '?tab=settings').get_data(as_text=True)
    data = MultiDict(page_form_fields(page, f'/settings/{section}'))
    for name, value in values.items():
        data.setlist(name, [value])
    response = client.post(f'{url}/settings/{section}', data=data)
    assert response.status_code == 302, response.get_data(as_text=True)


def _create(client, party, key, registration_mode, mode) -> str:
    response = client.post(
        f'{ADMIN}/for_party/{party.id}/create',
        data={
            'title': f'Cup {key}',
            'game': 'Quake',
            'category_id': str(
                tournament_category_service.get_tournament_categories_for_party(
                    party.id
                )[0].id
            ),
            'starts_at': '2026-12-01T18:00',
            'registration_mode': registration_mode,
            'team_size': '3',
            'participant_limit': '16',
            'structure_template': FORMATS[mode],
            'slug': key,
        },
    )
    assert response.status_code == 302, response.get_data(as_text=True)
    return response.location.split('?')[0]


@pytest.mark.parametrize(
    ('registration_mode', 'mode', 'coins', 'checkin'), CASES
)
def test_create_page_and_settings_store_what_the_wizard_stored(
    page_client,
    page_form_fields,
    party,
    registration_mode,
    mode,
    coins,
    checkin,
):
    key = _key(registration_mode, mode, coins, checkin)
    team = registration_mode == 'team'
    url = _create(page_client, party, key, registration_mode, mode)
    save = partial(_save, page_client, page_form_fields, url)

    save('registration', {'registration_deadline': '2026-12-01T17:00'})
    if checkin:
        save(
            'checkin',
            {
                'use_checkin': 'y',
                'checkin_open_at': '2026-12-01T17:00',
                'checkin_close_at': '2026-12-01T17:45',
            },
        )
    coin_values = {
        'coin_cost': '5' if coins else '0',
        'coin_refund_policy': 'until_start' if coins else 'until_first_match',
    }
    advanced = {'visible_on_site': 'y', 'registration_open': 'y'}
    if team:
        coin_values['coin_charge_mode'] = (
            'captain_only' if coins else 'all_members'
        )
        advanced.update(substitute_count='1', roster_lock_at='2026-12-01T17:30')
    save('coins', coin_values)
    save('advanced', advanced)

    assert _stored_row(party.id, key) == EXPECTED[key]
