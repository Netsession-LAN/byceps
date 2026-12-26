"""
Site app with the tournament system switched on.

The shared `site_app` fixture builds the app with the default config, in
which `tournament_enabled` is off, so `/tournaments` would not be
registered.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from dataclasses import replace

import pytest

from byceps.application import create_site_app
from byceps.byceps_app import BycepsApp
from byceps.config.models import SiteWebAppConfig, TournamentConfig
from byceps.services.site.models import Site


@pytest.fixture(scope='module')
def site_app(admin_app, make_byceps_config, site: Site) -> BycepsApp:
    byceps_config = replace(
        make_byceps_config(), tournament=TournamentConfig(enabled=True)
    )
    app_config = SiteWebAppConfig(
        server_name='www.acmecon.test', site_id=site.id
    )
    app = create_site_app(byceps_config, app_config)
    with app.app_context():
        return app
