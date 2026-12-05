"""Admin logo libraries: tournament logos and sponsor logos (upload,
rename, delete).
"""

import pytest

from byceps.services.tournament import logo_service, tournament_service
from byceps.services.tournament.models import (
    RegistrationMode,
    TournamentMode,
)

from .t1_logo_library_tests import *  # noqa: F403 (the shared tests)
from .t1_logo_library_tests import ADMIN_BASE_URL, Library

from tests.helpers import generate_token


def _create_tournament(party_id, admin, **kwargs):
    return tournament_service.create_tournament(
        party_id,
        f't1-uses-{generate_token().lower()}',
        'T1 Uses Asset',
        TournamentMode.duel,
        RegistrationMode.solo,
        admin,
        **kwargs,
    ).unwrap()


TOURNAMENT_LOGOS = Library(
    'tournament',
    'Turnierlogo',
    logo_service.get_tournament_logo_assets,
    'Das Logo wird von 1 Turnier(en) verwendet',
    lambda party_id, admin, url_path: _create_tournament(
        party_id, admin, logo_url=url_path
    ),
)
SPONSOR_LOGOS = Library(
    'sponsor',
    'Sponsor-Logo',
    logo_service.get_sponsor_logo_assets,
    'Das Logo wird von 1 gesponserten Turnier(en) verwendet',
    lambda party_id, admin, url_path: _create_tournament(
        party_id, admin, is_sponsored=True, sponsor_logo_url=url_path
    ),
)
LIBRARIES = [TOURNAMENT_LOGOS, SPONSOR_LOGOS]


@pytest.fixture(scope='module')
def libraries():
    return LIBRARIES


@pytest.fixture(params=LIBRARIES, ids=lambda library: library.segment)
def library(request):
    return request.param


def test_rename_sponsor_logo_normalizes_target_url(
    tourney_admin_client, tourney_party, uploaded
):
    asset = uploaded[SPONSOR_LOGOS.segment]
    label = f'T1 Sponsor Link {generate_token()}'

    tourney_admin_client.post(
        f'{ADMIN_BASE_URL}/logos/sponsor/{asset.id}',
        data={'label': label, 'target_url': 'example.org'},
    )

    renamed = logo_service.find_sponsor_logo_asset(asset.id)
    assert renamed.label == label
    assert renamed.target_url == 'https://example.org'
