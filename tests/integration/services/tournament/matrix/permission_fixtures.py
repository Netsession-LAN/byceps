"""
Fixtures of the permission matrix (permission tables): the three applications
with the tournament system switched on, the users of all roles, and
the worlds the requests go to.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, replace
from typing import Any

import pytest
from sqlalchemy import delete, select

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
from byceps.database import db
from byceps.services.authn.api import authn_api_service
from byceps.services.ticketing import ticket_creation_service

# Import the admin blueprint while no request context is active: its
# route config translates labels at import time.
from byceps.services.tournament.blueprints.admin import (  # noqa: F401
    views as _admin_views,
)
from byceps.services.tournament.dbmodels.rule_template import (
    DbTournamentRuleTemplate,
)
from byceps.services.tournament.models import RegistrationMode

from .permission_world import (
    build_admin_world,
    build_site_world,
    Cast,
    CHECKIN,
    create_tournament,
    DRAFT,
    PLAYING,
)

from tests.helpers import generate_token, log_in_user


ADMIN_PERMISSION = 'tournament.admin'
VIEW_PERMISSION = 'tournament.view'
ADMIN_ROLE_PERMISSIONS = {
    'user_without_tournament_permission': set(),
    'view_only': {VIEW_PERMISSION},
    'manage': {'tournament.manage'},
    'admin_assigned_without_view': {ADMIN_PERMISSION},
    'admin_not_assigned': {ADMIN_PERMISSION},
    'view_plus_assigned_referee': {VIEW_PERMISSION, ADMIN_PERMISSION},
    'referee_elsewhere': {VIEW_PERMISSION, ADMIN_PERMISSION},
}
SITE_ROLES_WITH_TICKET = (
    'ticket_not_in_tournament', 'solo_participant', 'captain', 'team_member',
    'substitute', 'captain_of_other_team', 'opponent_in_same_match',
)  # fmt: skip
PLAYERS = ('x1', 'x2', 'f2', 'y1', 'y2', 'newcomer')


@dataclass(frozen=True, kw_only=True)
class PermissionEnv:
    apps: dict[str, Any]
    cast: Cast
    site_party: Any
    parties: tuple[Any, Any]  # admin party, another party
    api_token: str
    shared: dict  # worlds that GET requests share, by phase

    def site_world(self, phase: str, *, shared: bool):
        if not shared:
            return build_site_world(self.site_party, self.cast, phase)
        key = f'site-{phase}'
        if key not in self.shared:
            self.shared[key] = build_site_world(
                self.site_party, self.cast, phase
            )
        return self.shared[key]

    def admin_world(self, *, shared: bool):
        if shared and 'admin' in self.shared:
            return self.shared['admin']
        roles = self.cast.roles
        world = build_admin_world(
            self.parties,
            self.cast,
            {
                'own': [
                    roles['admin_assigned_without_view'],
                    roles['view_plus_assigned_referee'],
                ],
                'other': [roles['referee_elsewhere']],
            },
        )
        if shared:
            self.shared['admin'] = world
        return world

    def off_site_slug(self) -> str:
        if 'off_site_slug' not in self.shared:
            tournament = create_tournament(
                self.parties[1], self.cast.admin, RegistrationMode.solo
            )
            self.shared['off_site_slug'] = tournament.slug
        return self.shared['off_site_slug']


def _app_config(make_byceps_config):
    return replace(
        make_byceps_config(), tournament=TournamentConfig(enabled=True)
    )


@pytest.fixture(scope='module')
def permission_apps(admin_app, make_byceps_config, site) -> dict:
    config = _app_config(make_byceps_config)
    return {
        'admin': create_admin_app(
            config, AdminWebAppConfig(server_name='admin.acmecon.test')
        ),
        'site': create_site_app(
            config,
            SiteWebAppConfig(server_name='www.acmecon.test', site_id=site.id),
        ),
        'api': create_api_app(
            config, ApiWebAppConfig(server_name='api.ns.test')
        ),
    }


def _give_ticket(category, user) -> None:
    # Set the user directly: appointing refuses suspended accounts.
    ticket_creation_service.create_ticket(category, user, user=user)


def _site_roles(make_user, make_admin, category) -> dict:
    roles = {'user_without_ticket': make_user('NoTicket_' + generate_token(6))}
    for role in SITE_ROLES_WITH_TICKET:
        roles[role] = make_user('P_' + generate_token(8))
    roles['referee_not_participating'] = make_admin(
        {ADMIN_PERMISSION}, 'Ref_' + generate_token(8)
    )
    roles['suspended'] = make_user('Susp_' + generate_token(8), suspended=True)
    roles['not_initialized'] = make_user(
        'Init_' + generate_token(8), initialized=False
    )
    for role, user in roles.items():
        if role != 'user_without_ticket':
            _give_ticket(category, user)
    return roles


@pytest.fixture(scope='module')
def permission_env(
    permission_apps, make_admin, make_user, make_party, brand, party,
    make_ticket_category,
) -> Iterator[PermissionEnv]:  # fmt: skip
    admin = make_admin(
        {'admin.access', VIEW_PERMISSION, 'tournament.manage'},
        'PermAdmin_' + generate_token(6),
    )
    admin_party = make_party(brand)
    category = make_ticket_category(party.id, 'Perm-' + generate_token())
    admin_category = make_ticket_category(
        admin_party.id, 'P-' + generate_token()
    )
    roles = _site_roles(make_user, make_admin, category)
    for role, permissions in ADMIN_ROLE_PERMISSIONS.items():
        roles[role] = make_admin({'admin.access', *permissions})
    players = {}
    for name in PLAYERS:
        players[name] = make_user(f'{name}_' + generate_token(8))
        _give_ticket(category, players[name])
        _give_ticket(admin_category, players[name])
    for user in [admin, *roles.values(), *players.values()]:
        log_in_user(user.id)
    token = authn_api_service.create_api_token(admin.id, set())
    templates_before = _rule_template_ids(party.id)
    yield PermissionEnv(
        apps=permission_apps,
        cast=Cast(admin=admin, roles=roles, players=players),
        site_party=party,
        parties=(admin_party, make_party(brand)),
        api_token=token.token,
        shared={},
    )
    # The site party is shared with other tests, which count its rule
    # templates: remove the ones this module created.
    _delete_rule_templates(_rule_template_ids(party.id) - templates_before)


def _rule_template_ids(party_id) -> set:
    return set(
        db.session.scalars(
            select(DbTournamentRuleTemplate.id).filter_by(party_id=party_id)
        )
    )


def _delete_rule_templates(template_ids: set) -> None:
    if template_ids:
        db.session.execute(
            delete(DbTournamentRuleTemplate).where(
                DbTournamentRuleTemplate.id.in_(template_ids)
            )
        )
        db.session.commit()


PHASES = (DRAFT, CHECKIN, PLAYING)
