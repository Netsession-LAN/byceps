"""
byceps.services.tournament.match_chat_authz
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Who may read and who may write in the chat of a match.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.authn.session.models import CurrentUser

from .match_chat_service import can_user_access_match_chat, MatchChatRef
from .tournament_authz import may_user_referee_tournament


def may_user_read_match_chat(user: CurrentUser) -> bool:
    """Messages are free text among players: only logged-in users
    read them.
    """
    return user.authenticated


def may_user_write_match_chat(user: CurrentUser, chat: MatchChatRef) -> bool:
    """The participants of the match, including all members of its
    teams, and the referees of its tournament write in the chat.
    """
    if not user.authenticated:
        return False

    return can_user_access_match_chat(
        chat,
        user.id,
        is_admin_or_referee=is_user_match_chat_admin(user, chat),
    )


def is_user_match_chat_admin(user: CurrentUser, chat: MatchChatRef) -> bool:
    """Return whether the user writes in the chat without taking part
    in the match: as a referee of its tournament.
    """
    return may_user_referee_tournament(user, chat.tournament_id)
