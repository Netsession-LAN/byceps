"""
Markers of the combination matrix:

-   `tournament_matrix`: layers A and B, and every other matrix test
    without a marker of its own (validity, state and permission tables,
    forms, times, pairs). Without `-m tournament_matrix` only the
    inventory test runs.
-   `tournament_matrix_short`: the short version (layer A with 2^n and
    2^n+1 participants), a part of `tournament_matrix`; selects it alone
    with `-m tournament_matrix_short`.
-   `tournament_matrix_nightly`: layer C (triples of switch values); runs
    only with `-m tournament_matrix_nightly`.
-   `tournament_completeness`: the completeness proofs of a recorded run;
    only with `-m tournament_completeness`.
-   `tournament_crossing`: the crossing, the subspaces T1–T5 and the
    separation proofs B1 and B2 (a night on a large machine); only with
    `-m tournament_crossing`.
-   `tournament_cross_check`: the crossing, the full cross product B3
    (days); only with `-m tournament_cross_check`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from itertools import count
import os
import secrets
from types import SimpleNamespace
import zlib

import pytest
from secret_type.containers import secret as secret_container

from byceps.services.authn.password import authn_password_domain_service

import tests.helpers

from . import determinism
from .world import Env


FULL = 'tournament_matrix'
SHORT = 'tournament_matrix_short'
NIGHTLY = 'tournament_matrix_nightly'
COMPLETENESS = 'tournament_completeness'
CROSSING = 'tournament_crossing'
CROSS_CHECK = 'tournament_cross_check'
MARKERS = (FULL, SHORT, NIGHTLY, COMPLETENESS, CROSSING, CROSS_CHECK)


def pytest_configure(config):
    for name, description in (
        (FULL, 'tournament combination matrix, layers A and B'),
        (SHORT, 'short version of the matrix, part of tournament_matrix'),
        (NIGHTLY, 'tournament combination matrix, layer C'),
        (COMPLETENESS, 'completeness proofs N1-N18 of a recorded run'),
        (CROSSING, 'crossing: subspaces T1-T5, separation proofs B1, B2'),
        (CROSS_CHECK, 'crossing: the full cross product B3'),
    ):
        config.addinivalue_line('markers', f'{name}: {description}')


# Matrix tests that run in every test run.
ALWAYS_RUN_FILES = frozenset({'test_inventory.py'})


def pytest_itemcollected(item):
    """Put a matrix test without a marker of its own behind
    `tournament_matrix`, so the normal run stays small."""
    if not _belongs_to_matrix(item) or item.path.name in ALWAYS_RUN_FILES:
        return
    if not any(item.get_closest_marker(name) for name in MARKERS):
        item.add_marker(FULL)


def pytest_collection_modifyitems(config, items):
    markexpr = config.getoption('markexpr') or ''
    shard = _parse_shard(os.environ.get(SHARD_VARIABLE, ''))
    selected, deselected = [], []
    for item in items:
        wanted = not _belongs_to_matrix(item) or _is_wanted(item, markexpr)
        if wanted and _is_in_shard(item, shard):
            selected.append(item)
        else:
            deselected.append(item)
    if deselected:
        config.hook.pytest_deselected(items=deselected)
        items[:] = selected


# Run the tests in several processes, each with a database of its own:
# `TOURNAMENT_MATRIX_SHARD=3/24` keeps the fourth of 24 parts. All
# invariants of a case stay in the same part, so its lifecycle runs once;
# other tests are split by module (by its path relative to the root, so
# the parts are the same on every machine) – except a module named
# `*_matrix.py`, a matrix of long tests of its own, which is split by
# test like this directory.
SHARD_VARIABLE = 'TOURNAMENT_MATRIX_SHARD'


def _parse_shard(value: str) -> tuple[int, int] | None:
    if not value:
        return None
    index, count = (int(part) for part in value.split('/'))
    return index, count


def _belongs_to_matrix(item) -> bool:
    return f'{os.sep}matrix{os.sep}' in str(item.path)


def _is_in_shard(item, shard: tuple[int, int] | None) -> bool:
    if shard is None:
        return True
    index, count = shard
    callspec = getattr(item, 'callspec', None)
    case = callspec.params.get('case') if callspec is not None else None
    case_id = getattr(case, 'id', None)  # other tests use `case` too
    if case_id is not None:
        key = case_id
    elif _belongs_to_matrix(item) or item.path.name.endswith('_matrix.py'):
        key = item.nodeid
    else:
        key = item.nodeid.split('::', 1)[0]
    return zlib.crc32(key.encode()) % count == index


def _is_wanted(item, markexpr: str) -> bool:
    if item.get_closest_marker(COMPLETENESS) is not None:
        return COMPLETENESS in markexpr
    for marker in (CROSSING, CROSS_CHECK):
        if item.get_closest_marker(marker) is not None:
            return marker in markexpr
    if item.get_closest_marker(NIGHTLY) is not None:
        return NIGHTLY in markexpr
    if item.get_closest_marker(FULL) is not None:
        return FULL in markexpr
    return True


@pytest.fixture(autouse=True)
def _fixed_randomness():
    """The same random draws in every run of a matrix test."""
    determinism.install()
    determinism.reseed()
    yield
    determinism.STATE.rng = None


@pytest.fixture
def matrix_env(admin_app, admin_user, brand, make_party, make_user,
                make_ticket_category) -> Env:  # fmt: skip
    return Env(
        admin=admin_user,
        make_party=lambda: make_party(brand),
        make_user=make_user,
        make_ticket_category=make_ticket_category,
    )


@pytest.fixture
def fast_users(monkeypatch):
    """The crossing creates thousands of users: a cheap password hash, and no
    full garbage collection each time a secret is dropped (90 % of the
    time of a user otherwise), names in the order they are made."""
    monkeypatch.setattr(
        authn_password_domain_service,
        '_PASSWORD_HASH_METHOD',
        'pbkdf2:sha256:1',
    )
    monkeypatch.setattr(secret_container, 'gc', SimpleNamespace(collect=int))
    monkeypatch.setattr(tests.helpers, 'token_hex', _ordered_token_hex)


# Generated names sort in the order they were made: the order of
# unseeded participants (by name) is then the same in every run of a
# case, so that its end state is too (B2, checksums of the result
# book). The prefix keeps the names of separate runs apart.
_TOKEN_PREFIX = secrets.randbits(12)
_TOKEN_COUNTER = count()


def _ordered_token_hex(nbytes: int = 32) -> str:
    value = (_TOKEN_PREFIX << 20) | next(_TOKEN_COUNTER)
    return f'{value:0{2 * nbytes}x}'[-2 * nbytes :]
