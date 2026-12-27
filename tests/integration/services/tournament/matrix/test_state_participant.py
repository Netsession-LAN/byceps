"""
State tables, participant level: every action on team `A`
in every participant status and check-in state, against the target
table `state_participant_action` (`state_targets.py`).

Runs with the full matrix (`-m tournament_matrix`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from dataclasses import replace

import pytest

from byceps.services.tournament import generation_participants

from .evidence_recorder import record_matrix_cell
from .permission_requests import Call, build_url
from .state_known import assert_state_cell
from .state_known_participant import ERROR_TEXTS, KNOWN_DEVIATIONS
from .state_recipes_participant import (
    build_cell_world,
    check_in_others,
    current_invite_code,
    is_placed,
    member_ids,
    new_name,
    participant,
    team_id,
    team_stage_id,
)
from .state_requests import Observation, StateRequest, observe_request
from .state_targets import load_rows


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]

ROWS = load_rows('state_participant_action')
ADMIN_TOURNAMENT = (
    '/tournaments/for_party/<party_id>/tournaments/<tournament_id>'
)
ADMIN_PARTICIPANT = ADMIN_TOURNAMENT + '/participants/<participant_id>'
ADMIN_TEAM = ADMIN_TOURNAMENT + '/teams/<participant_id>'
SITE_TOURNAMENT = '/tournaments/<slug>'
SITE_TEAM = SITE_TOURNAMENT + '/teams/<participant_id>'
NOT_PLACED = 'participant not placed'


@pytest.mark.tournament_matrix
@pytest.mark.parametrize('row', ROWS, ids=lambda row: row['cell'])
def test_participant_action(permission_env, row):
    observation = _observe(permission_env, row)
    record_matrix_cell(row['cell'])
    assert_state_cell(row, observation, KNOWN_DEVIATIONS, ERROR_TEXTS)


def _observe(env, row: dict) -> Observation:
    world = build_cell_world(env, row)
    if row['action'] == 'admin.stage_generate':
        return _observe_generation(env, world, row)
    request = _ACTIONS[(row['action'], row['variant'])](env, world)
    return observe_request(env, request, world)


# --- the requests -----------------------------------------------------------------


def _values(env, world, **more) -> dict:
    return {
        'party_id': world.party.id,
        'tournament_id': world.team.id,
        'participant_id': team_id(world),
        'slug': world.team.slug,
        'member_user_id': env.cast.roles['team_member'].id,
        **more,
    }


def _admin(env, world, rule: str, data=None, effect=None) -> StateRequest:
    url = build_url('admin', rule, _values(env, world))
    return StateRequest(
        app='admin',
        user=env.cast.admin,
        call=Call(method='POST', url=url, data=data),
        effect=effect,
    )


def _site(env, world, rule: str, data=None, effect=None):
    url = build_url('site', rule, _values(env, world))
    return StateRequest(
        app='site',
        user=env.cast.roles['captain'],
        call=Call(method='POST', url=url, data=data),
        effect=effect,
    )


def _status_is(status: str):
    return lambda world: participant(world).status == status


def _checkin_is(state: str):
    return lambda world: participant(world).checkin_state == state


def _remove(env, world):
    data = {'comment': 'Removed by the tournament staff'}
    effect = _status_is('dropped')
    return _admin(env, world, ADMIN_PARTICIPANT + '/remove', data, effect)


def _disqualify(env, world):
    data = {'reason_code': 'rules_violation', 'comment': 'Rules violation'}
    effect = _status_is('dropped')
    return _admin(env, world, ADMIN_PARTICIPANT + '/disqualify', data, effect)


def _set_ready(env, world):
    data, effect = {'status': 'ready'}, _status_is('ready')
    return _admin(env, world, ADMIN_PARTICIPANT + '/status', data, effect)


def _set_seed(env, world):
    effect = lambda world: participant(world).seed == 1  # noqa: E731
    return _admin(
        env, world, ADMIN_PARTICIPANT + '/seed', {'seed': '1'}, effect
    )


def _admin_check_in(env, world):
    data, effect = {'checked_in': '1'}, _checkin_is('checked_in')
    return _admin(env, world, ADMIN_PARTICIPANT + '/checkin', data, effect)


def _admin_revoke_check_in(env, world):
    data, effect = {'checked_in': '0'}, _checkin_is('pending')
    return _admin(env, world, ADMIN_PARTICIPANT + '/checkin', data, effect)


def _newcomer_joined(env):
    newcomer = env.cast.players['newcomer']
    return lambda world: newcomer.id in member_ids(world)


def _member_gone(env):
    member = env.cast.roles['team_member']
    return lambda world: member.id not in member_ids(world)


def _member_is_captain(env):
    member = env.cast.roles['team_member']
    return lambda world: participant(world).manager_user_id == member.id


def _admin_add_member(env, world):
    data = {'screen_name': env.cast.players['newcomer'].screen_name}
    effect = _newcomer_joined(env)
    return _admin(env, world, ADMIN_TEAM + '/members/add', data, effect)


def _admin_remove_member(env, world):
    rule = ADMIN_TEAM + '/members/<member_user_id>/remove'
    return _admin(env, world, rule, effect=_member_gone(env))


def _admin_set_captain(env, world):
    data = {'member_user_id': str(env.cast.roles['team_member'].id)}
    effect = _member_is_captain(env)
    return _admin(env, world, ADMIN_TEAM + '/captain', data, effect)


def _unregister(env, world):
    effect = _status_is('dropped')
    return _site(env, world, SITE_TOURNAMENT + '/unregister', effect=effect)


def _check_in(env, world):
    effect = _checkin_is('checked_in')
    return _site(env, world, SITE_TOURNAMENT + '/checkin', effect=effect)


def _update_team(env, world):
    name = new_name()
    effect = lambda world: participant(world).name == name  # noqa: E731
    return _site(env, world, SITE_TEAM + '/update', {'name': name}, effect)


def _regenerate_code(env, world):
    before = current_invite_code(world)
    effect = lambda world: current_invite_code(world) != before  # noqa: E731
    rule = SITE_TEAM + '/invite-code/regenerate'
    return _site(env, world, rule, effect=effect)


def _site_set_captain(env, world):
    rule = SITE_TEAM + '/members/<member_user_id>/captain'
    return _site(env, world, rule, effect=_member_is_captain(env))


def _site_remove_member(env, world):
    rule = SITE_TEAM + '/members/<member_user_id>/remove'
    return _site(env, world, rule, effect=_member_gone(env))


def _site_add_member(env, world):
    data = {'screen_name': env.cast.players['newcomer'].screen_name}
    effect = _newcomer_joined(env)
    return _site(env, world, SITE_TEAM + '/members/add', data, effect)


def _set_ready_state(env, world):
    ready = 'true' if participant(world).status == 'forming' else 'false'
    return _site(env, world, SITE_TEAM + '/ready', {'ready': ready})


def _join(env, world):
    data = {'invite_code': current_invite_code(world)}
    newcomer = env.cast.players['newcomer']
    effect = _newcomer_joined(env)
    rule = SITE_TOURNAMENT + '/teams/join'
    return replace(_site(env, world, rule, data, effect), user=newcomer)


_ACTIONS = {
    ('admin.participant_remove', '[draft]'): _remove,
    ('admin.participant_disqualify', '[playing]'): _disqualify,
    ('admin.participant_set_status', 'to ready [draft]'): _set_ready,
    ('admin.participant_set_seed', '[draft]'): _set_seed,
    (
        'admin.participant_set_checkin',
        'check in [live, not drawn]',
    ): _admin_check_in,
    (
        'admin.participant_set_checkin',
        'undo the check-in [live, not drawn]',
    ): _admin_revoke_check_in,
    ('admin.team_member_add', 'team [draft]'): _admin_add_member,
    (
        'admin.team_member_remove',
        'team, not the captain [draft]',
    ): _admin_remove_member,
    ('admin.team_captain_set', 'team [draft]'): _admin_set_captain,
    ('site.unregister', 'solo / captain [draft]'): _unregister,
    ('site.check_in_participant', 'solo / captain [window open]'): _check_in,
    ('site.update_team', 'name, picture [draft]'): _update_team,
    (
        'site.regenerate_team_invite_code',
        '[draft, before the roster lock]',
    ): _regenerate_code,
    (
        'site.assign_team_captain',
        '[draft, before the roster lock]',
    ): _site_set_captain,
    (
        'site.remove_team_member',
        '[draft, before the roster lock]',
    ): _site_remove_member,
    (
        'site.add_team_member',
        '[draft, before the roster lock]',
    ): _site_add_member,
    ('site.set_team_ready_state', '[draft]'): _set_ready_state,
    (
        'site.join_team',
        'another user joins this team [draft, before the roster lock]',
    ): _join,
}


# --- drawing: is team A placed? ---------------------------------------------------


def _observe_generation(env, world, row: dict) -> Observation:
    """Draw the stage (the admin form with the participants it offers)
    with the other teams checked in. Allowed means: team A is placed; a
    team A left out counts as refused."""
    check_in_others(world, env.cast)
    stage_id = team_stage_id(world)
    offered = generation_participants.get_stage_generation_participants(
        world.party.id, world.team.id, stage_id
    )
    rule = ADMIN_TOURNAMENT + '/stages/<stage_id>/generate'
    url = build_url('admin', rule, _values(env, world, stage_id=stage_id))
    ids = [str(p.id) for p in offered.unwrap()] if offered.is_ok() else []
    request = StateRequest(
        app='admin',
        user=env.cast.admin,
        call=Call(
            method='POST', url=url, data={'auto_seed_participant_ids': ids}
        ),
    )
    observation = observe_request(env, request, world)
    if row['expected'] == 'unreachable' or observation.status >= 500:
        return observation
    assert not observation.errors, f'drawing failed: {observation.errors}'
    if is_placed(world):
        return observation
    return Observation(status=observation.status, errors=[NOT_PLACED])
