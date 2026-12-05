"""
byceps.services.tournament.blueprints.admin.routes_overview_sponsor_logos
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Routes of the sponsor logo library (see `routes_overview`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import g, request
from flask_babel import gettext

from byceps.services.tournament.forms import (
    SponsorLogoForm,
    SponsorLogoUploadForm,
)
from byceps.services.tournament.logo_service import (
    delete_sponsor_logo_asset,
    get_sponsor_logo_assets,
    set_sponsor_logo_label,
    upload_sponsor_logo_image,
)
from byceps.services.tournament.models import LogoUpload
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.framework.templating import templated
from byceps.util.result import Err, Ok
from byceps.util.views import (
    permission_required,
    redirect_to,
)

from .result_helpers import get_party_or_404
from .wizard_lookups import (
    get_sponsor_logo_asset_or_404,
)


_SPONSOR_LOGO_INDEX = '.sponsor_logo_index'


def _to_logo_upload(form: SponsorLogoUploadForm) -> LogoUpload:
    return LogoUpload(
        stream=form.file.data.stream,
        label=form.label.data,
        original_filename=form.file.data.filename,
    )


@templated('admin/tournament/logo/sponsor_index')
def _render_sponsor_logo_index(party_id, erroneous_upload_form=None):
    party = get_party_or_404(party_id)
    upload_form = (
        erroneous_upload_form
        if erroneous_upload_form is not None
        else SponsorLogoUploadForm()
    )
    return {
        'party': party,
        'logo_assets': get_sponsor_logo_assets(),
        'upload_form': upload_form,
        'current_logo_subtab': 'sponsor',
    }


@permission_required('tournament.view')
def sponsor_logo_index(party_id, erroneous_upload_form=None):
    return _render_sponsor_logo_index(party_id, erroneous_upload_form)


@permission_required('tournament.manage')
def sponsor_logo_upload(party_id):
    party = get_party_or_404(party_id)
    form_data = request.form.copy()
    if request.files:
        form_data.update(request.files)
    form = SponsorLogoUploadForm(form_data)
    if not form.validate() or form.file.data is None:
        flash_error(gettext('Please select a file.'))
        return _render_sponsor_logo_index(party.id, form)

    match upload_sponsor_logo_image(
        party.id,
        g.user.as_user(),
        _to_logo_upload(form),
        target_url=form.target_url.data,
    ):
        case Ok(_):
            flash_success(gettext('Sponsor logo has been uploaded.'))
        case Err(message):
            flash_error(message)
            return _render_sponsor_logo_index(party.id, form)

    return redirect_to(_SPONSOR_LOGO_INDEX, party_id=party.id)


def register_sponsor_logo_upload_routes(blueprint):
    blueprint.add_url_rule(
        '/for_party/<party_id>/logos/sponsor',
        'sponsor_logo_index',
        sponsor_logo_index,
        methods=['GET'],
    )

    blueprint.add_url_rule(
        '/for_party/<party_id>/logos/sponsor/upload',
        'sponsor_logo_upload',
        sponsor_logo_upload,
        methods=['POST'],
    )


@permission_required('tournament.manage')
@templated('admin/tournament/logo/sponsor_update_form')
def sponsor_logo_update_form(logo_asset_id, erroneous_form=None):
    logo_asset = get_sponsor_logo_asset_or_404(logo_asset_id)
    party = get_party_or_404(logo_asset.party_id)
    form = (
        erroneous_form
        if erroneous_form is not None
        else SponsorLogoForm(
            data={
                'label': logo_asset.label,
                'target_url': logo_asset.target_url,
            }
        )
    )
    return {
        'party': party,
        'logo_asset': logo_asset,
        'form': form,
        'current_logo_subtab': 'sponsor',
    }


@permission_required('tournament.manage')
def sponsor_logo_update(logo_asset_id):
    logo_asset = get_sponsor_logo_asset_or_404(logo_asset_id)
    party = get_party_or_404(logo_asset.party_id)
    form = SponsorLogoForm(request.form)
    if not form.validate():
        return sponsor_logo_update_form(logo_asset.id, form)

    match set_sponsor_logo_label(
        logo_asset.id,
        g.user.as_user(),
        form.label.data,
        target_url=form.target_url.data,
    ):
        case Ok(_):
            flash_success(gettext('Sponsor logo has been renamed.'))
        case Err(message):
            flash_error(message)
            return sponsor_logo_update_form(logo_asset.id, form)

    return redirect_to(_SPONSOR_LOGO_INDEX, party_id=party.id)


@permission_required('tournament.manage')
def sponsor_logo_delete(logo_asset_id):
    logo_asset = get_sponsor_logo_asset_or_404(logo_asset_id)
    party = get_party_or_404(logo_asset.party_id)

    match delete_sponsor_logo_asset(logo_asset.id):
        case Ok(_):
            flash_success(gettext('Sponsor logo has been deleted.'))
        case Err(message):
            flash_error(message)

    return redirect_to(_SPONSOR_LOGO_INDEX, party_id=party.id)


def register_sponsor_logo_edit_routes(blueprint):
    blueprint.add_url_rule(
        '/logos/sponsor/<uuid:logo_asset_id>/update',
        'sponsor_logo_update_form',
        sponsor_logo_update_form,
        methods=['GET'],
    )

    blueprint.add_url_rule(
        '/logos/sponsor/<uuid:logo_asset_id>',
        'sponsor_logo_update',
        sponsor_logo_update,
        methods=['POST'],
    )

    blueprint.add_url_rule(
        '/logos/sponsor/<uuid:logo_asset_id>/delete',
        'sponsor_logo_delete',
        sponsor_logo_delete,
        methods=['POST'],
    )
