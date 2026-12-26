"""
byceps.services.tournament.blueprints.admin.routes_tournament_actions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Routes to show a participant and change the tournament status (see `routes_tournament`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import g
from flask_babel import gettext

from byceps.services.tournament import (
    participant_state,
    registration_validation,
    tournament_lifecycle_service,
    tournament_publication,
)
from byceps.services.tournament.forms import (
    AdminTeamMemberAddForm,
    ParticipantDisqualifyForm,
    ParticipantStatusForm,
)
from byceps.services.tournament.screen_name_suggestions import (
    get_suggested_screen_names_for_party,
)
from byceps.services.tournament.tournament_authz import (
    may_user_referee_tournament,
)
from byceps.services.user import user_service
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.framework.templating import templated
from byceps.util.result import Err, Ok
from byceps.util.views import permission_required, redirect_to

from .result_helpers import (
    _get_tournament_or_404,
    get_participant_or_404,
    get_party_or_404,
)
from .result_redirects import (
    redirect_to_related_tournament_view,
)


@permission_required('tournament.view')
@templated('admin/tournament/participant/view')
def participant_view(party_id, tournament_id, participant_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    participant = get_participant_or_404(
        party.id, tournament.id, participant_id
    )

    members_by_participant_id = (
        registration_validation.get_team_members_for_participants(
            {participant.id}
        )
    )
    members = members_by_participant_id.get(participant.id, [])
    member_user_ids = {member.user_id for member in members}
    user_ids = set(member_user_ids)
    if participant.manager_user_id is not None:
        user_ids.add(participant.manager_user_id)
    users_by_id = user_service.get_users_indexed_by_id(user_ids)

    return {
        'party': party,
        'tournament': tournament,
        'participant': participant,
        'members': members,
        'users_by_id': users_by_id,
        'suggested_screen_names': get_suggested_screen_names_for_party(
            party.id
        ),
        'participant_disqualify_form': ParticipantDisqualifyForm(
            data={'reason_code': 'admin_disqualification'}
        ),
        'status_form': ParticipantStatusForm(),
        'can_referee': may_user_referee_tournament(g.user, tournament.id),
        'team_member_add_form': AdminTeamMemberAddForm(),
        'active_participant_count': participant_state.count_active_participants_for_tournament(
            party.id, tournament.id
        ),
    }


def register_participant_view_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/participants/<uuid:participant_id>',
        'participant_view',
        participant_view,
        methods=['GET'],
    )


@permission_required('tournament.manage')
def publish(party_id, tournament_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    match tournament_lifecycle_service.publish_tournament(
        party.id, tournament.id, g.user.as_user()
    ):
        case Ok(_):
            flash_success(
                gettext(
                    'The tournament has been started. Registration is closed.'
                )
            )
        case Err(message):
            flash_error(message)

    return redirect_to_related_tournament_view(party.id, tournament.id)


@permission_required('tournament.manage')
def unpublish(party_id, tournament_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    match tournament_lifecycle_service.unpublish_tournament(
        party.id, tournament.id, g.user.as_user()
    ):
        case Ok(_):
            flash_success(gettext('The start has been undone.'))
        case Err(message):
            flash_error(message)

    return redirect_to_related_tournament_view(party.id, tournament.id)


@permission_required('tournament.manage')
def close(party_id, tournament_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    match tournament_lifecycle_service.close_tournament(
        party.id, tournament.id, g.user.as_user()
    ):
        case Ok(_):
            flash_success(gettext('Tournament has been completed.'))
        case Err(message):
            flash_error(message)

    return redirect_to_related_tournament_view(party.id, tournament.id)


@permission_required('tournament.manage')
def cancel(party_id, tournament_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    match tournament_lifecycle_service.cancel_tournament(
        party.id, tournament.id, g.user.as_user()
    ):
        case Ok(_):
            flash_success(gettext('Tournament has been canceled.'))
        case Err(message):
            flash_error(message)

    return redirect_to_related_tournament_view(party.id, tournament.id)


@permission_required('tournament.manage')
def open_registration(party_id, tournament_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    match tournament_publication.open_registration(
        party.id, tournament.id, g.user.as_user()
    ):
        case Ok(_):
            flash_success(
                gettext(
                    'The tournament has been published. Registration is open.'
                )
            )
        case Err(message):
            flash_error(message)

    return redirect_to_related_tournament_view(party.id, tournament.id)


@permission_required('tournament.manage')
def withdraw_publication(party_id, tournament_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    match tournament_publication.withdraw_publication(
        party.id, tournament.id, g.user.as_user()
    ):
        case Ok(_):
            flash_success(
                gettext(
                    'The publication has been withdrawn. Registration is '
                    'closed.'
                )
            )
        case Err(message):
            flash_error(message)

    return redirect_to_related_tournament_view(party.id, tournament.id)


def register_tournament_status_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/open_registration',
        'open_registration',
        open_registration,
        methods=['POST'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/withdraw_publication',
        'withdraw_publication',
        withdraw_publication,
        methods=['POST'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/publish',
        'publish',
        publish,
        methods=['POST'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/unpublish',
        'unpublish',
        unpublish,
        methods=['POST'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/close',
        'close',
        close,
        methods=['POST'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/cancel',
        'cancel',
        cancel,
        methods=['POST'],
    )


@permission_required('tournament.manage')
def delete(party_id, tournament_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)

    match tournament_lifecycle_service.delete_tournament(
        party.id, tournament.id, g.user.as_user()
    ):
        case Ok(_):
            flash_success(gettext('Tournament has been deleted.'))
            return redirect_to('.index', party_id=party.id)
        case Err(message):
            flash_error(message)
            return redirect_to_related_tournament_view(party.id, tournament.id)


def register_tournament_delete_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/delete',
        'delete',
        delete,
        methods=['POST'],
    )
