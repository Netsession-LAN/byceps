"""
The inventory of the tournament system
equals its target files.

The applications are built twice, with the tournament system switched
on and off; what exists only with it switched on belongs to it. No
database is needed.

Renew the target files after a deliberate change with::

    TOURNAMENT_INVENTORY_RENEW=1 uv run pytest \
        tests/integration/services/tournament/matrix/test_inventory.py

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from dataclasses import replace
import os

import pytest

from byceps.application import (
    create_admin_app,
    create_api_app,
    create_site_app,
)
from byceps.config.models import (
    AdminWebAppConfig,
    ApiWebAppConfig,
    SiteWebAppConfig,
    TournamentConfig,
)

from . import inventory_runtime
from .inventory import build_inventories, differences, summary
from .inventory_scopes import is_compared, load_scope, target_file, write_scope


RENEW_VARIABLE = 'TOURNAMENT_INVENTORY_RENEW'


def _build_apps(make_byceps_config, *, enabled: bool) -> dict:
    config = replace(
        make_byceps_config(metrics_enabled=True),
        tournament=TournamentConfig(enabled=enabled),
    )
    return {
        'admin': create_admin_app(
            config, AdminWebAppConfig(server_name='admin.inventory.test')
        ),
        'site': create_site_app(
            config,
            SiteWebAppConfig(
                server_name='www.inventory.test', site_id='inventory'
            ),
        ),
        'api': create_api_app(
            config, ApiWebAppConfig(server_name='api.inventory.test')
        ),
    }


@pytest.fixture(scope='module')
def inventories(make_byceps_config):
    apps_on = _build_apps(make_byceps_config, enabled=True)
    apps_off = _build_apps(make_byceps_config, enabled=False)
    return build_inventories(apps_on, apps_off)


def test_inventory_equals_target_files(inventories):
    renew = os.environ.get(RENEW_VARIABLE) == '1'
    problems = []
    for scope, inventory in inventories.items():
        if not is_compared(scope):
            continue
        if renew:
            write_scope(scope, inventory)
        path = target_file(scope)
        if not path.is_file():
            problems.append(f'{path.name} is missing')
            continue
        diff = differences(inventory, load_scope(scope))
        problems += [f'{path.name}: {line}' for line in diff]

    assert not problems, (
        f'The code differs from the inventory target files '
        f'({len(problems)} entries); renew them deliberately with '
        f'{RENEW_VARIABLE}=1:\n' + '\n'.join(problems[:200])
    )


def test_every_section_is_filled(inventories):
    """An empty section means a collector stopped finding anything."""
    core = summary(inventories['core'])
    empty = [section for section, count in core.items() if count == 0]

    assert not empty, empty


def test_every_admin_and_api_route_is_guarded(inventories):
    """Public pages exist only on the site; they are listed in the
    inventory with the guard `none`."""
    unguarded = [
        f'{r["app"]} {r["method"]} {r["rule"]}'
        for inventory in inventories.values()
        for r in inventory['routes']
        if r['app'] != 'site'
        and r['guard'] == 'none'
        and not r['endpoint'].endswith('.static')
    ]

    assert not unguarded, unguarded


def test_no_protocol_action_is_computed(inventories):
    """Every protocol action is spelled out where it is written, so the
    inventory lists the real names."""
    computed = [
        action
        for inventory in inventories.values()
        for action in inventory['audit_actions']
        if action.startswith('<computed')
    ]

    assert not computed, computed


def test_plain_global_belongs_to_the_file_that_registers_it(
    tmp_path, monkeypatch
):
    package = tmp_path / 'byceps' / 'services' / 'tournament'
    (package / 'extra').mkdir(parents=True)
    (package / 'extra' / 'registration.py').write_text(
        "add_app_template_global((1, 3), 'extra_counts')\n", encoding='utf-8'
    )
    monkeypatch.setattr(inventory_runtime, 'ROOT', tmp_path)
    monkeypatch.setattr(inventory_runtime, 'PACKAGE', package)

    origin = inventory_runtime._origin_of((1, 3), 'extra_counts')

    assert origin == 'byceps/services/tournament/extra/registration.py'


def test_unregistered_plain_global_belongs_to_the_core(tmp_path, monkeypatch):
    monkeypatch.setattr(inventory_runtime, 'PACKAGE', tmp_path)

    origin = inventory_runtime._origin_of((1, 3), 'nowhere_named')

    assert origin == 'byceps/services/tournament.py'
