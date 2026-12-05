"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask import Flask
import pytest

from byceps.blueprints import (
    admin as admin_blueprints,
    api as api_blueprints,
    site as site_blueprints,
)


def capture_blueprints(monkeypatch, module) -> list:
    captured: list = []

    if hasattr(module, 'get_common_blueprints'):
        monkeypatch.setattr(module, 'get_common_blueprints', lambda **_: [])

    def register_blueprints(_app, blueprints):
        captured.extend(blueprints)

    monkeypatch.setattr(module, 'register_blueprints', register_blueprints)
    return captured


@pytest.mark.parametrize(
    ('module', 'register_name', 'entry'),
    [
        (
            site_blueprints,
            'register_site_blueprints',
            ('services.tournament.blueprints.site', '/tournaments'),
        ),
        (
            admin_blueprints,
            'register_admin_blueprints',
            ('services.tournament.blueprints.admin', '/tournaments'),
        ),
        (
            api_blueprints,
            'register_api_blueprints',
            ('services.tournament.blueprints.api', '/tournaments'),
        ),
    ],
)
@pytest.mark.parametrize('enabled', [False, True])
def test_tournament_blueprints_follow_feature_switch(
    monkeypatch, module, register_name, entry, enabled
):
    captured = capture_blueprints(monkeypatch, module)
    register = getattr(module, register_name)

    register(Flask('byceps-test'), tournament_enabled=enabled)

    assert (entry in captured) == enabled
