"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.config.models import AppMode


@pytest.fixture(scope='package')
def app(make_app):
    tz = 'Europe/Berlin'

    app = make_app(
        AppMode.site,
        additional_config={
            'LOCALE': 'de',
            'TIMEZONE': tz,
            'BABEL_DEFAULT_TIMEZONE': tz,
        },
    )

    with app.app_context():
        yield app
