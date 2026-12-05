"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from uuid import UUID

import pytest

from byceps.services.authn.session.models import CurrentUser
from byceps.services.tournament import tournament_authz
from byceps.services.tournament.models import TournamentID
from byceps.services.user.models import User, UserID


USER_ID = UserID(UUID('0198e1c2-4a7b-7a51-a5b7-3f4a1f0e6c11'))
TOURNAMENT_ID = TournamentID(UUID('0198e1c2-4a7b-7a51-a5b7-3f4a1f0e6c22'))


def _current_user(permissions: set[str]) -> CurrentUser:
    user = User(
        id=USER_ID,
        screen_name='Referee',
        initialized=True,
        suspended=False,
        deleted=False,
        avatar_url='/static/avatar.svg',
    )
    return CurrentUser.create_authenticated(user, None, frozenset(permissions))


@pytest.mark.parametrize(
    ('permissions', 'admin_user_ids', 'expected'),
    [
        ({'tournament.manage'}, set(), True),
        ({'tournament.admin'}, {USER_ID}, True),
        ({'tournament.admin'}, set(), False),
        ({'tournament.view'}, {USER_ID}, False),
        (set(), {USER_ID}, False),
    ],
)
def test_may_user_referee_tournament(
    monkeypatch, permissions, admin_user_ids, expected
):
    monkeypatch.setattr(
        tournament_authz,
        'get_tournament_admin_user_ids',
        lambda tournament_id: admin_user_ids,
    )

    actual = tournament_authz.may_user_referee_tournament(
        _current_user(permissions), TOURNAMENT_ID
    )

    assert actual == expected
