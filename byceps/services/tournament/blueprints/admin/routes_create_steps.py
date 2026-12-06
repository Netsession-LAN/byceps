"""
byceps.services.tournament.blueprints.admin.routes_create_steps
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Routes of the tournament creation wizard: start, format,
schedule and review steps (see `routes_create`).

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import request

from byceps.services.tournament.blueprints.admin.routes_create_review_data import (
    get_selected_admin_users,
)
from byceps.services.tournament.forms import (
    TournamentWizardFormatForm,
    TournamentWizardScheduleForm,
)
from byceps.services.tournament.models import (
    CoinChargeMode,
    RegistrationMode,
)
from byceps.services.tournament.tournament_category_service import (
    get_tournament_categories_for_party,
)
from byceps.services.tournament.tournament_rule_template_service import (
    get_tournament_rule_templates_for_party,
)
from byceps.util.framework.templating import templated
from byceps.util.views import permission_required, redirect_to

from .wizard_forms import (
    build_wizard_format_form,
    build_wizard_schedule_form,
)
from .wizard_helpers import (
    parse_admin_user_ids,
    serialize_datetime_local,
    set_create_wizard_state,
)
from .wizard_step_access import open_create_wizard_step


@permission_required('tournament.manage')
def create_form(party_id):
    return redirect_to('.create_wizard_format', party_id=party_id)


@permission_required('tournament.manage')
def create(party_id):
    return redirect_to('.create_wizard_format', party_id=party_id)


@permission_required('tournament.manage')
@templated('admin/tournament/wizard/format')
def create_wizard_format(party_id, erroneous_form=None):
    access = open_create_wizard_step(party_id, 'format')
    if access.redirect is not None:
        return access.redirect
    party, state = access.party, access.state
    form, _ = build_wizard_format_form(
        party.id,
        state=state,
        erroneous_form=erroneous_form,
    )

    return {
        'party': party,
        'form': form,
        'wizard_step': 'format',
    }


@permission_required('tournament.manage')
def create_wizard_format_submit(party_id):
    access = open_create_wizard_step(party_id, 'format')
    if access.redirect is not None:
        return access.redirect
    party, state = access.party, access.state
    form, available_admin_user_ids = build_wizard_format_form(
        party.id,
        state=state,
        erroneous_form=TournamentWizardFormatForm(request.form),
    )
    if not form.validate():
        return create_wizard_format(party.id, form)

    selected_admin_user_ids = parse_admin_user_ids(
        form.admin_user_ids.data, available_admin_user_ids
    )
    registration_mode = RegistrationMode(form.registration_mode.data)

    state.update(
        {
            'category_id': form.category_id.data,
            'mode': form.mode.data,
            'registration_mode': form.registration_mode.data,
            'team_size': 1
            if registration_mode == RegistrationMode.solo
            else form.team_size.data,
            'substitute_count': 0
            if registration_mode == RegistrationMode.solo
            else form.substitute_count.data,
            'participant_limit': form.participant_limit.data,
            'coin_cost': form.coin_cost.data,
            'coin_refund_policy': form.coin_refund_policy.data,
            'coin_charge_mode': CoinChargeMode.all_members.value
            if registration_mode == RegistrationMode.solo
            else form.coin_charge_mode.data,
            'admin_user_ids': [
                str(user_id) for user_id in selected_admin_user_ids
            ],
        }
    )
    set_create_wizard_state(party.id, state)

    return redirect_to('.create_wizard_details', party_id=party.id)


def register_create_start_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/create',
        'create_form',
        create_form,
        methods=['GET'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>',
        'create',
        create,
        methods=['POST'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/create/format',
        'create_wizard_format',
        create_wizard_format,
        methods=['GET'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/create/format',
        'create_wizard_format_submit',
        create_wizard_format_submit,
        methods=['POST'],
    )


@permission_required('tournament.manage')
@templated('admin/tournament/wizard/schedule')
def create_wizard_schedule(party_id, erroneous_form=None):
    access = open_create_wizard_step(party_id, 'schedule')
    if access.redirect is not None:
        return access.redirect
    party, state = access.party, access.state

    form = build_wizard_schedule_form(
        party=party,
        state=state,
        erroneous_form=erroneous_form,
    )

    return {
        'party': party,
        'form': form,
        'wizard_step': 'schedule',
    }


@permission_required('tournament.manage')
def create_wizard_schedule_submit(party_id):
    access = open_create_wizard_step(party_id, 'schedule')
    if access.redirect is not None:
        return access.redirect
    party, state = access.party, access.state

    form = TournamentWizardScheduleForm(request.form)
    if not form.validate():
        return create_wizard_schedule(party.id, form)

    state.update(
        {
            'starts_at': serialize_datetime_local(form.starts_at.data),
            'visible_on_site': bool(form.visible_on_site.data),
            'registration_open': bool(form.registration_open.data),
            'registration_deadline': serialize_datetime_local(
                form.registration_deadline.data
            ),
            'roster_lock_at': serialize_datetime_local(
                form.roster_lock_at.data
            ),
            'checkin_open_at': serialize_datetime_local(
                form.checkin_open_at.data
            ),
            'checkin_close_at': serialize_datetime_local(
                form.checkin_close_at.data
            ),
        }
    )
    set_create_wizard_state(party.id, state)

    return redirect_to('.create_wizard_review', party_id=party.id)


def register_create_schedule_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/create/schedule',
        'create_wizard_schedule',
        create_wizard_schedule,
        methods=['GET'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/create/schedule',
        'create_wizard_schedule_submit',
        create_wizard_schedule_submit,
        methods=['POST'],
    )


@permission_required('tournament.manage')
@templated('admin/tournament/wizard/review')
def create_wizard_review(party_id):
    access = open_create_wizard_step(party_id, 'review')
    if access.redirect is not None:
        return access.redirect
    party, state = access.party, access.state

    categories_by_id = {
        str(category.id): category
        for category in get_tournament_categories_for_party(party.id)
    }
    selected_admin_users = get_selected_admin_users(state)
    rule_templates_by_slug = {
        template.slug: template
        for template in get_tournament_rule_templates_for_party(party.id)
    }
    selected_rules_template = rule_templates_by_slug.get(
        state.get('rules_page_slug')
    )

    return {
        'party': party,
        'state': state,
        'selected_category': categories_by_id.get(state.get('category_id')),
        'selected_admin_users': selected_admin_users,
        'selected_rules_template': selected_rules_template,
        'wizard_step': 'review',
    }


def register_create_review_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/create/review',
        'create_wizard_review',
        create_wizard_review,
        methods=['GET'],
    )
