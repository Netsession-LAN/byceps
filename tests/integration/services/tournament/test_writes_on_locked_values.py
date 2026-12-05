"""
Writes that decide on the values stored when the tournament is locked,
not on a copy read before: a settings section, the structure from a
template, the lineup form of a match.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import func, select, update

from byceps.database import db
from byceps.services.tournament import (
    match_queries,
    participant_admin_service,
    slot_assignment,
    stage_structure_service,
    tournament_service,
)
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.dbmodels.audit import DbTournamentAuditLog
from byceps.services.tournament.models import StageType, TournamentMode
from byceps.services.tournament.stage_template_models import StageTemplate
from byceps.services.tournament.tournament_queries import (
    get_stages_for_tournament,
)
from byceps.util.result import Err, Ok

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _give_tickets,
    _make_users,
)


def _change_stored(tournament_id, **values) -> None:
    """What another action commits after the tournament was read."""
    db.session.execute(
        update(DbTournament).filter_by(id=tournament_id).values(**values)
    )
    db.session.commit()


def _stored(tournament_id) -> DbTournament:
    db.session.expire_all()
    return db.session.get(DbTournament, tournament_id)


def test_settings_change_keeps_what_was_committed_meanwhile(
    admin_app, party, admin_user
):
    tournament = _create_solo_duel(
        party.id, admin_user, 'locked-settings-', 'Locked Settings'
    )
    _change_stored(tournament.id, visible_on_site=False)

    result = tournament_service.update_tournament_fields(
        party.id, tournament.id, admin_user, {'title': 'New Title'}
    )

    assert result.is_ok()
    stored = _stored(tournament.id)
    assert stored.title == 'New Title'
    assert not stored.visible_on_site


def test_refused_template_leaves_the_mode(admin_app, party, admin_user):
    tournament = _create_solo_duel(
        party.id, admin_user, 'locked-structure-', 'Locked Structure'
    )
    template = StageTemplate(
        key='refusing',
        mode=TournamentMode.ffa,
        label=lambda: 'Refusing',
        description=lambda: '',
        make_fields=dict,
        apply=lambda request: Err('refused'),
    )

    result = stage_structure_service.create_structure(
        tournament, template, {}, admin_user
    )

    assert result.is_err()
    assert _stored(tournament.id).mode == TournamentMode.duel.value
    assert not get_stages_for_tournament(party.id, tournament.id)


def test_structure_uses_the_stored_values(admin_app, party, admin_user):
    tournament = _create_solo_duel(
        party.id, admin_user, 'stored-structure-', 'Stored Structure'
    )
    _change_stored(tournament.id, registration_open=False)
    template = StageTemplate(
        key='nothing',
        mode=TournamentMode.ffa,
        label=lambda: 'Nothing',
        description=lambda: '',
        make_fields=dict,
        apply=_commit_nothing,
    )

    result = stage_structure_service.create_structure(
        tournament, template, {}, admin_user
    )

    assert result.is_ok()
    stored = _stored(tournament.id)
    assert stored.mode == TournamentMode.ffa.value
    assert not stored.registration_open


def _commit_nothing(request):
    db.session.commit()
    return Ok([])


def test_unchanged_slot_of_a_lineup_writes_nothing(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _create_solo_duel(
        party.id, admin_user, 'locked-lineup-', 'Locked Lineup'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main Bracket',
    )
    users = _make_users(make_user, 'NS_Lineup_', 4)
    _give_tickets(party.id, users, make_ticket_category)
    for user in users:
        participant_admin_service.add_user_participant_by_admin(
            party.id, tournament.id, user, admin_user
        ).unwrap()
    matches = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    match = next(match for match in matches if match.round_no == 1)
    slots = match_queries.get_match_slots_for_match(match.id)
    entries_before = _audit_entry_count()

    result = slot_assignment.set_match_slot_participant_by_admin(
        party.id,
        tournament.id,
        slot_assignment.MatchSlotAssignment(
            match_id=match.id,
            slot_no=slots[0].slot_no,
            participant_id=slots[0].participant_id,
            only_if_changed=True,
        ),
        admin_user,
    )

    assert result.is_ok()
    assert _audit_entry_count() == entries_before


def _audit_entry_count() -> int:
    return db.session.scalar(select(func.count(DbTournamentAuditLog.id)))
