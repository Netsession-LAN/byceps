"""
byceps.services.tournament.blueprints.admin.routes_matches_edit
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Routes to edit matches: slots, host, walkover, result deletion,
schedule and disputes (see `routes_participants_matches`).

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from uuid import UUID

from flask import g, request
from flask_babel import gettext, to_utc

from byceps.services.tournament.flatout2_rounds import (
    set_flatout2_match_host_by_admin,
)
from byceps.services.tournament.forms import (
    MatchDisputeForm,
    MatchScheduleForm,
    MatchWalkoverForm,
)
from byceps.services.tournament.match_dispute import (
    MatchDispute,
    open_match_dispute,
)
from byceps.services.tournament.match_schedule import (
    MatchReschedule,
    reschedule_match,
)
from byceps.services.tournament.result_deletion import (
    delete_match_result_by_admin,
)
from byceps.services.tournament.result_service import (
    apply_walkover_result,
    WalkoverSubmission,
)
from byceps.services.tournament.slot_assignment import (
    MatchSlotAssignment,
    set_match_slot_participant_by_admin,
)
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.result import Err, Ok
from byceps.util.views import permission_required

from .result_helpers import (
    _get_tournament_or_404,
    get_or_create_idempotency_key,
    get_party_or_404,
)
from .result_redirects import (
    redirect_to_match_or_tournament_view,
)


def _parse_form_uuid(field_name: str) -> tuple[bool, UUID | None]:
    """Return whether the optional UUID field is valid, and its value."""
    raw_value = (request.form.get(field_name) or '').strip()
    if not raw_value:
        return True, None

    try:
        return True, UUID(raw_value)
    except ValueError:
        return False, None


def _get_form_comment() -> str | None:
    return (request.form.get('comment') or '').strip() or None


@permission_required('tournament.manage')
def match_slot_set(party_id, tournament_id, match_id, slot_no):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    participant_id_valid, participant_id = _parse_form_uuid('participant_id')
    if not participant_id_valid:
        flash_error(gettext('Invalid participant.'))
        return redirect_to_match_or_tournament_view(
            party.id, tournament.id, match_id
        )

    comment = _get_form_comment()
    match set_match_slot_participant_by_admin(
        party.id,
        tournament.id,
        MatchSlotAssignment(
            match_id=match_id,
            slot_no=slot_no,
            participant_id=participant_id,
            comment=comment,
        ),
        g.user.as_user(),
    ):
        case Ok(_):
            flash_success(gettext('Match slot has been updated.'))
        case Err(message):
            flash_error(message)

    return redirect_to_match_or_tournament_view(
        party.id, tournament.id, match_id
    )


@permission_required('tournament.manage')
def match_host_set(party_id, tournament_id, match_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    raw_host_participant_id = (
        request.form.get('host_participant_id') or ''
    ).strip()
    host_participant_id = None
    if raw_host_participant_id:
        try:
            host_participant_id = UUID(raw_host_participant_id)
        except ValueError:
            flash_error(gettext('Invalid host.'))
            return redirect_to_match_or_tournament_view(
                party.id, tournament.id, match_id
            )

    match set_flatout2_match_host_by_admin(
        party.id,
        tournament.id,
        match_id,
        host_participant_id,
        g.user.as_user(),
    ):
        case Ok(_):
            flash_success(gettext('FlatOut 2 host has been updated.'))
        case Err(message):
            flash_error(message)

    return redirect_to_match_or_tournament_view(
        party.id, tournament.id, match_id
    )


def register_match_slot_host_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/matches/<uuid:match_id>/slots/<int:slot_no>',
        'match_slot_set',
        match_slot_set,
        methods=['POST'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/matches/<uuid:match_id>/host',
        'match_host_set',
        match_host_set,
        methods=['POST'],
    )


@permission_required('tournament.manage')
def match_set_walkover(party_id, tournament_id, match_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    form = MatchWalkoverForm(request.form)
    if not form.validate():
        flash_error(gettext('Invalid data for the walkover win.'))
        return redirect_to_match_or_tournament_view(
            party.id, tournament.id, match_id
        )

    idempotency_key = get_or_create_idempotency_key(form.idempotency_key.data)

    match apply_walkover_result(
        party.id,
        tournament.id,
        match_id,
        g.user.as_user(),
        WalkoverSubmission(
            winner_slot=form.winner_slot.data,
            idempotency_key=idempotency_key,
            comment=form.comment.data,
            correlation_id=request.headers.get('X-Correlation-ID'),
        ),
    ):
        case Ok(_):
            flash_success(gettext('Walkover win has been saved.'))
        case Err(message):
            flash_error(message)

    return redirect_to_match_or_tournament_view(
        party.id, tournament.id, match_id
    )


@permission_required('tournament.manage')
def match_delete_result(party_id, tournament_id, match_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    match delete_match_result_by_admin(
        party.id,
        tournament.id,
        match_id,
        g.user.as_user(),
    ):
        case Ok(_):
            flash_success(gettext('Result has been deleted.'))
        case Err(message):
            flash_error(message)

    return redirect_to_match_or_tournament_view(
        party.id, tournament.id, match_id
    )


def register_match_walkover_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/matches/<uuid:match_id>/walkover',
        'match_set_walkover',
        match_set_walkover,
        methods=['POST'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/matches/<uuid:match_id>/result/delete',
        'match_delete_result',
        match_delete_result,
        methods=['POST'],
    )


@permission_required('tournament.manage')
def match_reschedule(party_id, tournament_id, match_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    form = MatchScheduleForm(request.form)
    if not form.validate():
        flash_error(gettext('Invalid scheduling data.'))
        return redirect_to_match_or_tournament_view(
            party.id, tournament.id, match_id
        )

    match reschedule_match(
        party.id,
        tournament.id,
        match_id,
        g.user.as_user(),
        MatchReschedule(
            scheduled_at=to_utc(form.scheduled_at.data),
            comment=form.comment.data,
            correlation_id=request.headers.get('X-Correlation-ID'),
        ),
    ):
        case Ok(_):
            flash_success(gettext('Match has been rescheduled.'))
        case Err(message):
            flash_error(message)

    return redirect_to_match_or_tournament_view(
        party.id, tournament.id, match_id
    )


@permission_required('tournament.manage')
def match_dispute(party_id, tournament_id, match_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    form = MatchDisputeForm(request.form)
    if not form.validate():
        flash_error(gettext('Invalid dispute data.'))
        return redirect_to_match_or_tournament_view(
            party.id, tournament.id, match_id
        )

    match open_match_dispute(
        party.id,
        tournament.id,
        match_id,
        g.user.as_user(),
        MatchDispute(
            reason_code=form.reason_code.data,
            comment=form.comment.data,
            correlation_id=request.headers.get('X-Correlation-ID'),
        ),
    ):
        case Ok(_):
            flash_success(gettext('Dispute has been opened.'))
        case Err(message):
            flash_error(message)

    return redirect_to_match_or_tournament_view(
        party.id, tournament.id, match_id
    )


def register_match_schedule_dispute_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/matches/<uuid:match_id>/reschedule',
        'match_reschedule',
        match_reschedule,
        methods=['POST'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/matches/<uuid:match_id>/dispute',
        'match_dispute',
        match_dispute,
        methods=['POST'],
    )
