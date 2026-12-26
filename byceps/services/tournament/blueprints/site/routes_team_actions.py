"""
byceps.services.tournament.blueprints.site.routes_team_actions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Registration and team management actions of players and captains.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import (
    g,
    redirect,
    request,
    url_for,
)
from flask_babel import gettext

from byceps.services.tournament.coin_service import (
    get_coin_name_arguments_for_party,
)
from byceps.services.tournament.forms import (
    TeamCreationForm,
    TeamJoinForm,
)
from byceps.services.tournament.models import (
    LogoUpload,
    RegistrationMode,
    TournamentStatus,
)
from byceps.services.tournament.registration_service import (
    deregister_user,
    register_user,
)
from byceps.services.tournament.team_captain_service import (
    create_team_for_captain,
    TeamUpdate,
    update_managed_team_for_captain,
)
from byceps.services.tournament.team_logo_uploads import (
    upload_logo_for_managed_team,
    upload_logo_for_new_team,
)
from byceps.services.tournament.tournament_queries import (
    get_stages_for_tournament,
)
from byceps.services.tournament.tournament_situation import (
    check_action,
    TournamentAction,
)
from byceps.services.tournament.tourney_registration_checks import (
    get_entry_refusal,
)
from byceps.services.user import user_service
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.framework.templating import templated
from byceps.util.views import login_required, redirect_to

from .blueprint import blueprint
from .builder_helpers import get_builder_preliminary_stages
from .common import _get_tournament_or_404
from .common_navigation import get_main_nav_current_page_id
from .stage_filters import (
    uses_only_ffa_simple_stages,
    uses_only_flatout2_stages,
)
from .user_state_helpers import get_registration_state_for_tournament
from .user_state_memberships import get_captain_team_for_current_user


_VIEW_TEAM = '.view_team'
_CREATE_TEAM_FORM = '.create_team_form'


@blueprint.post('/<slug>/register')
@login_required
def register(slug):
    tournament = _get_tournament_or_404(slug)

    user = user_service.get_user(g.user.id)
    result = register_user(g.party.id, tournament.id, user)

    if result.is_ok():
        flash_success(gettext('You have been registered.'))
    else:
        flash_error(result.unwrap_err())

    return redirect(url_for('tournament.view_overview', slug=slug))


@blueprint.post('/<slug>/unregister')
@login_required
def unregister(slug):
    tournament = _get_tournament_or_404(slug)

    user = user_service.get_user(g.user.id)
    result = deregister_user(g.party.id, tournament.id, user)

    if result.is_ok():
        flash_success(gettext('You have been unregistered.'))
    else:
        flash_error(result.unwrap_err())

    return redirect(url_for('tournament.view_overview', slug=slug))


def _get_insufficient_coins_message() -> str:
    return gettext(
        'You currently do not have enough %(coins)s for this tournament.',
        **get_coin_name_arguments_for_party(g.party.id),
    )


@blueprint.get('/<slug>/teams/create')
@login_required
@templated
def create_team_form(slug):
    tournament = _get_tournament_or_404(slug)
    stages = get_stages_for_tournament(g.party.id, tournament.id)
    is_flatout2_tournament = uses_only_flatout2_stages(stages, [])
    registration_state = get_registration_state_for_tournament(tournament)

    if tournament.registration_mode == RegistrationMode.solo:
        flash_error(gettext('This tournament allows solo registrations only.'))
        return redirect_to('.view_participants', slug=slug)

    if not registration_state['can_register_team']:
        return _refuse_team_creation(tournament.id, slug, registration_state)

    # The page offers to create a team or join one by invite code: only
    # if the user could enter at all (as for the more lenient of both).
    entry_refusal = get_entry_refusal(
        tournament, g.user.id, check_capacity=False, joins_existing_team=True
    )
    if entry_refusal is not None:
        flash_error(entry_refusal)
        return redirect_to('.view_participants', slug=slug)

    current_page_id = get_main_nav_current_page_id()

    return {
        'tournament': tournament,
        'form': TeamCreationForm(),
        'join_form': TeamJoinForm(),
        'hide_bracket_tab': uses_only_ffa_simple_stages(stages, []),
        'show_preliminaries_tab': bool(get_builder_preliminary_stages(stages))
        and not is_flatout2_tournament,
        'current_page': current_page_id,
        'current_tournament_page': 'overview',
    }


def _refuse_team_creation(tournament_id, slug, registration_state):
    """Send a captain to the own team, everyone else to the list of
    participants, with the reason."""
    captain_team = get_captain_team_for_current_user(tournament_id)
    if captain_team is not None:
        flash_error(
            gettext('You are already actively registered for this tournament.')
        )
        return redirect_to(
            _VIEW_TEAM, slug=slug, participant_id=captain_team.id
        )
    if registration_state['insufficient_coins']:
        flash_error(_get_insufficient_coins_message())
    else:
        flash_error(gettext('Team registrations are currently not available.'))
    return redirect_to('.view_participants', slug=slug)


@blueprint.post('/<slug>/teams/create')
@login_required
def create_team(slug):
    tournament = _get_tournament_or_404(slug)
    form = _build_team_form()
    if not form.validate():
        flash_error(gettext('Invalid team data.'))
        return redirect_to(_CREATE_TEAM_FORM, slug=slug)

    user = user_service.get_user(g.user.id)
    team_logo_url = None
    logo_file = request.files.get('logo_file')
    if logo_file is not None and logo_file.filename:
        upload_result = upload_logo_for_new_team(
            g.party.id,
            tournament,
            user,
            _to_logo_upload(logo_file, form.name.data),
        )
        if upload_result.is_err():
            flash_error(upload_result.unwrap_err())
            return redirect_to(_CREATE_TEAM_FORM, slug=slug)
        team_logo_url = upload_result.unwrap()

    result = create_team_for_captain(
        g.party.id,
        tournament.id,
        user,
        form.name.data,
        team_logo_url=team_logo_url,
    )
    if result.is_ok():
        flash_success(gettext('The team has been created.'))
        team = result.unwrap()
        return redirect_to(_VIEW_TEAM, slug=slug, participant_id=team.id)
    else:
        flash_error(result.unwrap_err())

    return redirect_to(_CREATE_TEAM_FORM, slug=slug)


@blueprint.post('/<slug>/teams/<uuid:participant_id>/update')
@login_required
def update_team(slug, participant_id):
    tournament = _get_tournament_or_404(slug)
    situation_check = check_action(
        tournament.status, TournamentAction.manage_participants
    )
    if situation_check.is_err():
        flash_error(situation_check.unwrap_err())
        return redirect_to(_VIEW_TEAM, slug=slug, participant_id=participant_id)

    form = _build_team_form()
    if tournament.status == TournamentStatus.draft and not form.validate():
        flash_error(gettext('Invalid team data.'))
        return redirect_to(_VIEW_TEAM, slug=slug, participant_id=participant_id)

    user = user_service.get_user(g.user.id)
    logo_file = request.files.get('logo_file')
    replace_logo = _is_logo_replacement(logo_file)
    team_logo_url = None
    if replace_logo:
        upload_result = _upload_team_logo(
            tournament, participant_id, user, logo_file, form.name.data
        )
        if upload_result.is_err():
            flash_error(upload_result.unwrap_err())
            return redirect_to(
                _VIEW_TEAM, slug=slug, participant_id=participant_id
            )
        team_logo_url = upload_result.unwrap()

    result = update_managed_team_for_captain(
        g.party.id,
        tournament.id,
        participant_id,
        user,
        TeamUpdate(
            name=_get_team_update_name(tournament, form),
            logo_url=team_logo_url,
            replace_logo=replace_logo,
        ),
    )
    _flash_team_update_result(result)

    return redirect_to(_VIEW_TEAM, slug=slug, participant_id=participant_id)


def _build_team_form() -> TeamCreationForm:
    form_fields = request.form.copy()
    if request.files:
        form_fields.update(request.files)

    return TeamCreationForm(form_fields)


def _upload_team_logo(tournament, participant_id, user, logo_file, label):
    return upload_logo_for_managed_team(
        g.party.id,
        tournament.id,
        participant_id,
        user,
        _to_logo_upload(logo_file, label),
    )


def _to_logo_upload(logo_file, label: str) -> LogoUpload:
    return LogoUpload(
        stream=logo_file.stream,
        label=label,
        original_filename=logo_file.filename,
    )


def _is_logo_replacement(logo_file) -> bool:
    return bool(logo_file is not None and logo_file.filename)


def _get_team_update_name(tournament, form) -> str:
    return (
        form.name.data
        if tournament.status == TournamentStatus.draft
        else request.form.get('name', '')
    )


def _flash_team_update_result(result) -> None:
    if result.is_ok():
        flash_success(gettext('The team has been updated.'))
    else:
        flash_error(result.unwrap_err())
