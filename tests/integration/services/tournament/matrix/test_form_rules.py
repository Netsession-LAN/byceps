"""
Completeness proof N10: every form field sent valid, and invalid once
per validation rule, through the route that validates the form.

The cases come from the field definitions (`form_cases.py`), the
routes from `form_routes.py`. Target per case:

-   valid (whole form, or one field at a bound of its rule): the form
    validates without an error, no server error;
-   invalid: the rule rejects the field, no server error, nothing
    stored changes.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from tests.helpers import http_client

from .form_cases import form_cases, missing_derivations
from .form_observer import observed_forms, resolve
from .form_routes import BINDINGS, build_world
from .inventory import load_target
from .permission_requests import build_url, snapshot
from .proof_findings import FORM_FINDINGS
from .proof_known import assert_proof


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]

FORMS = load_target()['forms']
CASES = form_cases(FORMS)
ROUTES = {
    (route['app'], route['endpoint'].rsplit('.', 1)[1]): route['rule']
    for route in load_target()['routes']
    if route['method'] == 'POST'
}


def test_every_form_has_a_route():
    names = {name.split(':')[1] for name in FORMS}
    assert sorted(names - BINDINGS.keys()) == [], 'forms without a route'
    assert sorted(BINDINGS.keys() - names) == [], 'routes of unknown forms'
    for binding in BINDINGS.values():
        assert (binding.app, binding.endpoint) in ROUTES, binding.endpoint


def test_every_rule_has_cases():
    assert missing_derivations(FORMS) == []


@pytest.fixture(scope='module')
def form_worlds(permission_env):
    worlds = {}

    def world_for(context: str):
        if context not in worlds:
            worlds[context] = build_world(permission_env, context)
        return worlds[context]

    return permission_env, world_for


@pytest.mark.parametrize('case', CASES, ids=lambda case: case.id)
def test_form_rule(form_worlds, case):
    env, world_for = form_worlds
    binding = BINDINGS[case.form_class_name]
    world = world_for(binding.context)
    if binding.prepare is not None:
        binding.prepare(env, world)
    data = {**binding.baseline(world), **resolve(case.values)}
    response, observation, changed = _submit(env, world, binding, data)
    assert_proof(
        case.id, _violations(case, response, observation, changed),
        FORM_FINDINGS,
    )  # fmt: skip


def _url(binding, world) -> str:
    rule = ROUTES[(binding.app, binding.endpoint)]
    return build_url(binding.app, rule, binding.values(world))


def _submit(env, world, binding, data):
    user = world.users[binding.user]
    ids = (world.tournament_ids, world.party_ids)
    with http_client(env.apps[binding.app], user_id=user.id) as client:
        for name in binding.before:
            earlier = BINDINGS[name]
            client.post(
                _url(earlier, world), data=resolve(earlier.baseline(world))
            )
        before = snapshot(*ids)
        with observed_forms() as observation:
            response = client.post(_url(binding, world), data=data)
    return response, observation, snapshot(*ids) != before


def _violations(case, response, observation, changed) -> list[str]:
    violations = []
    if response.status_code >= 500:
        violations.append(f'server error {response.status_code}')
    errors = observation.errors_of(case.form_class_name)
    if errors is None:
        return [*violations, 'the route did not validate the form']
    if case.valid:
        rejected = {name: text for name, text in errors.items() if text}
        if rejected:
            violations.append(f'valid submission rejected: {rejected}')
        return violations
    if not observation.rejected(case.form_class_name, case.field, case.rule):
        violations.append(f'{case.rule} did not reject {case.field}')
    if changed:
        violations.append('stored state changed although rejected')
    return violations
