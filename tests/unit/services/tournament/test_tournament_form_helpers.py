"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from uuid import uuid4

import pytest

from byceps.services.tournament.blueprints.admin.tournament_creation import (
    build_unique_slug,
)
from byceps.services.tournament.blueprints.admin.tournament_form_helpers import (
    parse_admin_user_ids,
    parse_category_id,
    slugify_tournament_title,
)


@pytest.mark.parametrize('raw_category_id', [None, '', 'not-a-uuid'])
def test_parse_category_id_rejects_invalid_values(raw_category_id):
    assert parse_category_id(raw_category_id) is None


def test_parse_category_id_accepts_uuid():
    category_id = uuid4()

    assert parse_category_id(str(category_id)) == category_id


def test_parse_admin_user_ids_keeps_only_available_valid_ids():
    valid_id = str(uuid4())
    available = {valid_id, 'broken'}

    selected = parse_admin_user_ids(
        [valid_id, 'broken', str(uuid4())], available
    )

    assert {str(user_id) for user_id in selected} == {valid_id}
    assert parse_admin_user_ids(None, available) == set()


def test_slugify_tournament_title():
    assert slugify_tournament_title('  Größte LAN-Party 2026! ') == (
        'grote-lan-party-2026'
    )
    assert len(slugify_tournament_title('x' * 100)) == 60


@pytest.mark.parametrize(
    ('title', 'taken', 'expected'),
    [
        ('Rocket Cup', set(), 'rocket-cup'),
        ('Rocket Cup', {'rocket-cup'}, 'rocket-cup-2'),
        ('Rocket Cup', {'rocket-cup', 'rocket-cup-2'}, 'rocket-cup-3'),
        ('!!!', set(), None),
        ('x' * 70, {'x' * 60}, 'x' * 58 + '-2'),
    ],
)
def test_build_unique_slug(title, taken, expected):
    assert build_unique_slug(title, taken.__contains__) == expected


def test_build_unique_slug_gives_up_after_many_tries():
    assert build_unique_slug('Cup', lambda slug: True) is None
