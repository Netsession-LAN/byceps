"""
Who reads and who writes in the chat on the page of a match.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from dataclasses import dataclass
from typing import Any

import pytest

from byceps.services.tournament import (
    team_captain_service,
    team_invite_service,
    tournament_admin_service,
)
from byceps.services.tournament.match_chat_service import (
    MatchChatRef,
    get_match_chat_messages,
    post_match_chat_message,
)
from byceps.services.tournament.models import StageType

from tests.helpers import generate_token, http_client, log_in_user
from tests.integration.services.tournament.service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _create_team_duel,
    _generate_matches,
    _give_tickets,
    _invite_code,
    _make_users,
    _publish,
    _register_with_tickets,
)


BASE_URL = 'http://www.acmecon.test/tournaments'

# The site locale is German.
HISTORY_ENTRY = 'Match ist spielbereit.'
LOGIN_HINT = 'Bitte anmelden, um den Chat zu lesen.'
READERS_HINT = 'Alle angemeldeten Benutzer können die Nachrichten lesen.'
PARTICIPANTS_ONLY_HINT = (
    'Nur Admins und Teilnehmer dieses Matches können hier schreiben.'
)


@dataclass(frozen=True, kw_only=True)
class ChatMatch:
    party_id: Any
    tournament: Any
    match: Any
    players: list

    @property
    def url(self) -> str:
        return f'{BASE_URL}/{self.tournament.slug}/matches/{self.match.id}'

    @property
    def message_bodies(self) -> list[str]:
        messages = get_match_chat_messages(
            self.party_id, self.tournament.id, self.match.id
        )
        return [message.body for message in messages]


def _go_live_with_match(party, admin_user, tournament) -> Any:
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Bracket',
    )
    _publish(party.id, tournament.id, admin_user)
    return _generate_matches(party.id, tournament.id, stage.id, admin_user)[0]


@pytest.fixture(scope='module')
def chat_match(site_app, party, admin_user, make_user, make_ticket_category):
    """A match of two solo players with one chat message of the first."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-chat-', 'Chat Cup'
    )
    players = _make_users(make_user, 'ChatPlayer_', 2)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    match = _go_live_with_match(party, admin_user, tournament)
    assert post_match_chat_message(
        MatchChatRef(
            party_id=party.id, tournament_id=tournament.id, match_id=match.id
        ),
        players[0].id,
        'Server is 10.0.0.5, password is swordfish',
    ).is_ok()
    return ChatMatch(
        party_id=party.id, tournament=tournament, match=match, players=players
    )


def _post_message(site_app, chat_match, user, body):
    log_in_user(user.id)
    with http_client(site_app, user_id=user.id) as client:
        return client.post(chat_match.url + '/chat', data={'body': body})


def test_guest_sees_the_history_but_no_chat_message(site_app, chat_match):
    with http_client(site_app) as client:
        response = client.get(chat_match.url)

    assert response.status_code == 200
    assert HISTORY_ENTRY in response.text
    assert 'swordfish' not in response.text
    assert 'ChatPlayer_' not in response.text.split(HISTORY_ENTRY)[1]
    assert LOGIN_HINT in response.text
    assert PARTICIPANTS_ONLY_HINT not in response.text


def test_guest_cannot_write(site_app, chat_match):
    with http_client(site_app) as client:
        response = client.post(
            chat_match.url + '/chat', data={'body': 'Message of a guest'}
        )

    assert response.status_code == 302
    assert '/authentication/log_in' in response.location
    assert 'Message of a guest' not in chat_match.message_bodies


def test_logged_in_user_reads_the_chat_but_cannot_write(
    site_app, chat_match, make_user
):
    visitor = make_user('ChatVisitor_' + generate_token())
    log_in_user(visitor.id)

    with http_client(site_app, user_id=visitor.id) as client:
        response = client.get(chat_match.url)

    assert response.status_code == 200
    assert HISTORY_ENTRY in response.text
    assert 'swordfish' in response.text
    assert LOGIN_HINT not in response.text
    assert PARTICIPANTS_ONLY_HINT in response.text
    assert 'name="body"' not in response.text

    post_response = _post_message(
        site_app, chat_match, visitor, 'Message of a visitor'
    )

    assert post_response.status_code == 302
    assert 'Message of a visitor' not in chat_match.message_bodies


def test_participant_writes_and_is_told_who_reads(site_app, chat_match):
    player = chat_match.players[1]
    log_in_user(player.id)

    with http_client(site_app, user_id=player.id) as client:
        response = client.get(chat_match.url)

    assert 'name="body"' in response.text
    assert READERS_HINT in response.text

    post_response = _post_message(
        site_app, chat_match, player, 'Message of the opponent'
    )

    assert post_response.status_code == 302
    assert 'Message of the opponent' in chat_match.message_bodies


def test_manager_writes_without_taking_part(site_app, chat_match, make_admin):
    manager = make_admin({'tournament.manage'}, 'ChatAdmin_' + generate_token())

    post_response = _post_message(
        site_app, chat_match, manager, 'Message of a manager'
    )

    assert post_response.status_code == 302
    assert 'Message of a manager' in chat_match.message_bodies


@pytest.mark.parametrize('assigned', [True, False])
def test_referee_writes_in_the_tournament_assigned_to_only(
    site_app, chat_match, admin_user, make_admin, assigned
):
    referee = make_admin({'tournament.admin'}, 'ChatRef_' + generate_token())
    if assigned:
        tournament_admin_service.set_tournament_admin_user_ids(
            chat_match.party_id,
            chat_match.tournament.id,
            {referee.id},
            admin_user,
        ).unwrap()
    body = f'Message of a referee, assigned: {assigned}'

    post_response = _post_message(site_app, chat_match, referee, body)

    assert post_response.status_code == 302
    assert (body in chat_match.message_bodies) == assigned


def test_team_member_who_is_not_captain_writes(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-chat-teams-',
        'Chat Team Cup',
        team_size=2,
        substitute_count=0,
    )
    users = _make_users(make_user, 'ChatTeamPlayer_', 4)
    _give_tickets(party.id, users, make_ticket_category)
    for captain, mate in (users[:2], users[2:]):
        team = team_captain_service.create_team_for_captain(
            party.id, tournament.id, captain, 'Team ' + generate_token()
        ).unwrap()
        assert team_invite_service.join_team_by_invite_code(
            party.id, tournament.id, _invite_code(team.id), mate
        ).is_ok()
        assert team_captain_service.set_managed_team_ready_state(
            party.id, tournament.id, team.id, captain, ready=True
        ).is_ok()
    match = _go_live_with_match(party, admin_user, tournament)
    chat_match = ChatMatch(
        party_id=party.id, tournament=tournament, match=match, players=users
    )

    post_response = _post_message(
        site_app, chat_match, users[1], 'Message of a team member'
    )

    assert post_response.status_code == 302
    assert 'Message of a team member' in chat_match.message_bodies


def test_participant_of_another_match_cannot_write(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-chat-four-', 'Chat Cup of Four'
    )
    players = _make_users(make_user, 'ChatFourPlayer_', 4)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    match = _go_live_with_match(party, admin_user, tournament)
    chat_match = ChatMatch(
        party_id=party.id, tournament=tournament, match=match, players=players
    )

    for player in players:
        _post_message(
            site_app, chat_match, player, f'Message of {player.screen_name}'
        )

    # Only the two players of this match got through.
    assert len(chat_match.message_bodies) == 2
