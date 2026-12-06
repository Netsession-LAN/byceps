"""
byceps.services.tournament.notifications.blueprints.admin.routes_forum_images
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Routes of the Discord forum image library.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import abort, g, request
from flask_babel import gettext

from byceps.services.tournament.blueprints.admin.result_helpers import (
    get_party_or_404,
)
from byceps.services.tournament.forms import (
    ManagedLogoLabelForm,
    ManagedLogoUploadForm,
)
from byceps.services.tournament.notifications.logo_discord_forum_images import (
    delete_discord_forum_image_asset,
    find_discord_forum_image_asset,
    get_discord_forum_image_assets,
    set_discord_forum_image_label,
    upload_discord_forum_image,
)
from byceps.services.tournament.notifications.models import (
    DiscordForumImageAssetID,
)
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.framework.templating import templated
from byceps.util.result import Err, Ok
from byceps.util.views import (
    permission_required,
    redirect_to,
)


_DISCORD_FORUM_IMAGE_INDEX = '.discord_forum_image_index'


def get_discord_forum_image_asset_or_404(image_asset_id):
    image_asset = find_discord_forum_image_asset(
        DiscordForumImageAssetID(image_asset_id)
    )
    if image_asset is None:
        abort(404)

    return image_asset


@permission_required('tournament.view')
@templated('admin/tournament/logo/discord_forum_index')
def discord_forum_image_index(party_id, erroneous_upload_form=None):
    party = get_party_or_404(party_id)
    upload_form = erroneous_upload_form
    if upload_form is None:
        upload_form = ManagedLogoUploadForm()
    return {
        'party': party,
        'logo_assets': get_discord_forum_image_assets(),
        'upload_form': upload_form,
        'current_logo_subtab': 'discord_forum',
    }


@permission_required('tournament.manage')
def discord_forum_image_upload(party_id):
    party = get_party_or_404(party_id)
    form_data = request.form.copy()
    if request.files:
        form_data.update(request.files)
    form = ManagedLogoUploadForm(form_data)
    if not form.validate() or form.file.data is None:
        flash_error(gettext('Please select a file.'))
        return discord_forum_image_index(party.id, form)

    match upload_discord_forum_image(
        party.id,
        g.user.as_user(),
        form.file.data.stream,
        label=form.label.data,
        original_filename=form.file.data.filename,
    ):
        case Ok(_):
            flash_success(gettext('Discord forum image has been uploaded.'))
        case Err(message):
            flash_error(message)
            return discord_forum_image_index(party.id, form)

    return redirect_to(_DISCORD_FORUM_IMAGE_INDEX, party_id=party.id)


@permission_required('tournament.manage')
@templated('admin/tournament/logo/discord_forum_update_form')
def discord_forum_image_update_form(image_asset_id, erroneous_form=None):
    image_asset = get_discord_forum_image_asset_or_404(image_asset_id)
    party = get_party_or_404(image_asset.party_id)
    form = erroneous_form
    if form is None:
        form = ManagedLogoLabelForm(data={'label': image_asset.label})
    return {
        'party': party,
        'logo_asset': image_asset,
        'form': form,
        'current_logo_subtab': 'discord_forum',
    }


@permission_required('tournament.manage')
def discord_forum_image_update(image_asset_id):
    image_asset = get_discord_forum_image_asset_or_404(image_asset_id)
    party = get_party_or_404(image_asset.party_id)
    form = ManagedLogoLabelForm(request.form)
    if not form.validate():
        return discord_forum_image_update_form(image_asset.id, form)

    match set_discord_forum_image_label(
        image_asset.id, g.user.as_user(), form.label.data
    ):
        case Ok(_):
            flash_success(gettext('Discord forum image has been renamed.'))
        case Err(message):
            flash_error(message)
            return discord_forum_image_update_form(image_asset.id, form)

    return redirect_to(_DISCORD_FORUM_IMAGE_INDEX, party_id=party.id)


@permission_required('tournament.manage')
def discord_forum_image_delete(image_asset_id):
    image_asset = get_discord_forum_image_asset_or_404(image_asset_id)
    party = get_party_or_404(image_asset.party_id)

    match delete_discord_forum_image_asset(image_asset.id):
        case Ok(_):
            flash_success(gettext('Discord forum image has been deleted.'))
        case Err(message):
            flash_error(message)

    return redirect_to(_DISCORD_FORUM_IMAGE_INDEX, party_id=party.id)


def register_discord_forum_image_upload_routes(blueprint) -> None:
    blueprint.add_url_rule(
        '/for_party/<party_id>/logos/discord-forum',
        view_func=discord_forum_image_index,
        methods=['GET'],
    )
    blueprint.add_url_rule(
        '/for_party/<party_id>/logos/discord-forum/upload',
        view_func=discord_forum_image_upload,
        methods=['POST'],
    )


def register_discord_forum_image_edit_routes(blueprint) -> None:
    blueprint.add_url_rule(
        '/logos/discord-forum/<uuid:image_asset_id>/update',
        view_func=discord_forum_image_update_form,
        methods=['GET'],
    )
    blueprint.add_url_rule(
        '/logos/discord-forum/<uuid:image_asset_id>',
        view_func=discord_forum_image_update,
        methods=['POST'],
    )
    blueprint.add_url_rule(
        '/logos/discord-forum/<uuid:image_asset_id>/delete',
        view_func=discord_forum_image_delete,
        methods=['POST'],
    )
