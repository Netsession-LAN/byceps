"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from dataclasses import fields, replace
from datetime import datetime
from types import SimpleNamespace

from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
    RegistrationMode,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    field_values_from_tournament,
    TournamentFieldValues,
)


STORED = TournamentFieldValues(
    mode=TournamentMode.ffa,
    registration_mode=RegistrationMode.team,
    title='Cup',
    subtitle='Finals',
    logo_url='/logo.png',
    is_sponsored=True,
    sponsor_logo_url='/sponsor.png',
    game='Quake',
    starts_at=datetime(2026, 12, 5, 18, 0),
    visible_on_site=False,
    registration_open=False,
    rules_page_slug='rules',
    registration_deadline=datetime(2026, 12, 5, 16, 0),
    roster_lock_at=datetime(2026, 12, 5, 16, 30),
    checkin_open_at=datetime(2026, 12, 5, 17, 0),
    checkin_close_at=datetime(2026, 12, 5, 17, 30),
    team_size=4,
    substitute_count=1,
    participant_limit=16,
    coin_cost=5,
    coin_refund_policy=CoinRefundPolicy.until_start,
    coin_charge_mode=CoinChargeMode.all_members,
)


def _tournament(values: TournamentFieldValues) -> SimpleNamespace:
    attrs = {
        field.name: getattr(values, field.name) for field in fields(values)
    }
    return SimpleNamespace(id='t', slug='cup', **attrs)


def test_every_field_is_taken_from_the_tournament():
    assert field_values_from_tournament(_tournament(STORED)) == STORED


def test_replacing_one_field_keeps_all_others():
    values = replace(
        field_values_from_tournament(_tournament(STORED)), title='Renamed'
    )

    for field in fields(values):
        expected = (
            'Renamed' if field.name == 'title' else getattr(STORED, field.name)
        )
        assert getattr(values, field.name) == expected, field.name
