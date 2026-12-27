"""
Late registration: after the start, the field stays open until it is
drawn. Switched off, a started tournament refuses as before.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import field_membership
from byceps.services.tournament import (
    checkin_service,
    participant_admin_service,
    registration_service,
    tournament_lifecycle_service,
    tournament_queries,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentAuditLog,
    DbTournamentParticipant,
)
from byceps.services.tournament.late_registration import (
    late_registration_queries,
    late_registration_service,
)
from byceps.services.tournament.late_registration.dbmodels import (
    DbTournamentLateRegistration,
)
from byceps.services.tournament.models import (
    CheckinState,
    ParticipantStatus,
    ParticipantType,
)
from byceps.util.uuid import generate_uuid7

from .late_registration_helpers import (
    end_checkin,
    load_tournament,
    make_late_registration_tournament,
    make_players,
)
from .service_test_helpers import _generate_matches


STARTED = 'Die Anmeldung ist nur vor dem Turnierstart möglich.'
CHECKIN_ENDED = (
    'Der Check-in ist beendet. Bitte die Turnier-Admins, dich hinzuzufügen.'
)


def _register(tournament, player):
    return registration_service.register_user(
        tournament.party_id, tournament.id, player
    )


def _withdraw(tournament, player):
    return registration_service.deregister_user(
        tournament.party_id, tournament.id, player
    )


def _add_by_admin(tournament, player, admin_user):
    return participant_admin_service.add_user_participant_by_admin(
        tournament.party_id, tournament.id, player, admin_user
    )


def _field_names(tournament) -> set[str]:
    return {
        participant.name
        for participant in tournament_queries.get_participants_for_tournament(
            tournament.party_id, tournament.id
        )
        if participant.status.value != 'dropped'
    }


def test_switched_off_a_started_tournament_refuses_as_before(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    players = make_players(party, make_user, make_ticket_category, 4)
    tournament, _ = make_late_registration_tournament(
        party, admin_user, players[:2], enabled=False
    )

    entry = _register(tournament, players[2])
    withdrawal = _withdraw(tournament, players[0])
    addition = _add_by_admin(tournament, players[3], admin_user)

    assert entry.unwrap_err() == STARTED
    assert withdrawal.is_err()
    assert addition.is_err()
    assert not late_registration_queries.is_enabled(tournament.id)


def test_players_register_and_withdraw_after_the_start_until_the_draw(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    players = make_players(party, make_user, make_ticket_category, 4)
    tournament, stage = make_late_registration_tournament(
        party, admin_user, players[:2]
    )

    entry = _register(tournament, players[2])
    withdrawal = _withdraw(tournament, players[0])
    _generate_matches(party.id, tournament.id, stage.id, admin_user)
    entry_after_draw = _register(tournament, players[3])
    withdrawal_after_draw = _withdraw(tournament, players[1])

    assert entry.is_ok()
    assert withdrawal.is_ok()
    assert entry_after_draw.unwrap_err() == STARTED
    assert withdrawal_after_draw.is_err()
    assert _field_names(tournament) == {
        players[1].screen_name,
        players[2].screen_name,
    }


def test_admins_add_participants_after_the_start_until_the_draw(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    players = make_players(party, make_user, make_ticket_category, 4)
    tournament, stage = make_late_registration_tournament(
        party, admin_user, players[:2]
    )

    addition = _add_by_admin(tournament, players[2], admin_user)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)
    addition_after_draw = _add_by_admin(tournament, players[3], admin_user)

    assert addition.is_ok()
    assert addition_after_draw.is_err()
    assert players[2].screen_name in _field_names(tournament)


def test_the_participant_limit_still_applies(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    players = make_players(party, make_user, make_ticket_category, 3)
    tournament, _ = make_late_registration_tournament(
        party, admin_user, players[:2], participant_limit=2
    )

    entry = _register(tournament, players[2])

    assert entry.unwrap_err() == 'Das Turnier ist voll.'


def test_after_the_checkin_only_admins_add_and_those_count_as_checked_in(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    players = make_players(party, make_user, make_ticket_category, 4)
    tournament, _ = make_late_registration_tournament(
        party, admin_user, players[:2]
    )
    tournament = end_checkin(tournament.id)

    entry = _register(tournament, players[2])
    late = _add_by_admin(tournament, players[3], admin_user).unwrap()
    checkin_service.mark_missed_checkins(tournament)
    db.session.commit()
    participants = tournament_queries.get_participants_for_tournament(
        party.id, tournament.id
    )
    present = checkin_service.select_checked_in_participants(
        tournament, participants
    )

    assert entry.unwrap_err() == CHECKIN_ENDED
    assert [p.id for p in present] == [late.id]
    assert _checkin_state(late.id) == CheckinState.pending.value


def test_without_late_registration_a_participant_added_later_has_to_check_in(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    players = make_players(party, make_user, make_ticket_category, 3)
    tournament, _ = make_late_registration_tournament(
        party, admin_user, players[:2], enabled=False
    )
    tournament = end_checkin(tournament.id)

    late = _add_directly(tournament, players[2])

    assert checkin_service.has_checkin(tournament, participant_id=late)


def test_switch_is_refused_once_the_field_is_drawn(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    players = make_players(party, make_user, make_ticket_category, 2)
    tournament, stage = make_late_registration_tournament(
        party, admin_user, players, enabled=False
    )
    switched_on = late_registration_service.set_enabled(
        party.id, tournament.id, True, admin_user
    )
    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    switched_off = late_registration_service.set_enabled(
        party.id, tournament.id, False, admin_user
    )

    assert switched_on.is_ok()
    assert switched_off.is_err()
    assert late_registration_queries.is_enabled(tournament.id)
    assert _audit_actions(tournament.id) == ['late_registration_enabled']


def test_switching_on_is_refused_where_an_extension_decides_the_field(
    admin_app, party, admin_user, make_user, make_ticket_category, monkeypatch
):
    players = make_players(party, make_user, make_ticket_category, 2)
    tournament, _ = make_late_registration_tournament(
        party, admin_user, players, enabled=False
    )
    monkeypatch.setattr(
        field_membership, '_manager_checks', [lambda tournament_id: True]
    )

    switched_on = late_registration_service.set_enabled(
        party.id, tournament.id, True, admin_user
    )

    assert switched_on.unwrap_err() == (
        'Ein Turnier mit Teilfeldern oder mit Teilnehmern aus Tickets hat '
        'kein Nachmelden.'
    )
    assert not late_registration_queries.is_enabled(tournament.id)
    assert _audit_actions(tournament.id) == []


def test_switched_on_it_stays_out_where_an_extension_decides_the_field(
    admin_app, party, admin_user, make_user, make_ticket_category, monkeypatch
):
    players = make_players(party, make_user, make_ticket_category, 3)
    tournament, _ = make_late_registration_tournament(
        party, admin_user, players[:2]
    )
    monkeypatch.setattr(
        field_membership, '_manager_checks', [lambda tournament_id: True]
    )

    entry = _register(tournament, players[2])
    addition = _add_by_admin(tournament, players[2], admin_user)

    assert late_registration_queries.is_enabled(tournament.id)
    assert not late_registration_queries.is_in_effect(tournament.id)
    assert entry.unwrap_err() == STARTED
    assert addition.is_err()


def test_switching_twice_changes_nothing_and_off_removes_the_row(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    players = make_players(party, make_user, make_ticket_category, 2)
    tournament, _ = make_late_registration_tournament(
        party, admin_user, players
    )

    again = late_registration_service.set_enabled(
        party.id, tournament.id, True, admin_user
    )
    off = late_registration_service.set_enabled(
        party.id, tournament.id, False, admin_user
    )

    assert again.is_ok()
    assert off.is_ok()
    assert not late_registration_queries.is_enabled(tournament.id)
    assert _audit_actions(tournament.id) == [
        'late_registration_enabled',
        'late_registration_disabled',
    ]


def test_deleting_the_tournament_deletes_the_switch(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    players = make_players(party, make_user, make_ticket_category, 2)
    tournament, _ = make_late_registration_tournament(
        party, admin_user, players
    )
    _cancel(tournament, admin_user)

    assert tournament_lifecycle_service.delete_tournament(
        party.id, tournament.id, admin_user
    ).is_ok()

    assert db.session.get(DbTournamentLateRegistration, tournament.id) is None


def _checkin_state(participant_id):
    db.session.expire_all()
    return db.session.get(DbTournamentParticipant, participant_id).checkin_state


def _add_directly(tournament, player):
    """A participant that joins after the check-in (written directly,
    as late registration is switched off)."""
    participant_id = generate_uuid7()
    db.session.add(
        DbTournamentParticipant(
            participant_id,
            tournament.id,
            ParticipantType.user,
            player.screen_name,
            datetime.utcnow(),
            user_id=player.id,
            manager_user_id=player.id,
            status=ParticipantStatus.ready,
        )
    )
    db.session.commit()
    return participant_id


def _audit_actions(tournament_id) -> list[str]:
    return list(
        db.session.scalars(
            select(DbTournamentAuditLog.action)
            .filter_by(object_id=tournament_id)
            .filter(DbTournamentAuditLog.action.like('late_registration_%'))
            .order_by(DbTournamentAuditLog.created_at)
        )
    )


def _cancel(tournament, admin_user):
    tournament_lifecycle_service.cancel_tournament(
        tournament.party_id, tournament.id, admin_user
    )
    return load_tournament(tournament.id)
