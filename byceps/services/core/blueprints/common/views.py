"""
byceps.services.core.blueprints.common.views
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import date, datetime
from typing import Any

from flask import g, redirect, render_template

from byceps.byceps_app import get_current_byceps_app
from byceps.util import turnstile
from byceps.util.framework.blueprint import create_blueprint
from byceps.util.framework.flash import flash_error
from byceps.util.navigation import Navigation
from byceps.util.upload_size import (
    get_same_host_referrer_path,
    get_upload_too_large_message,
)


blueprint = create_blueprint('core_common', __name__)


@blueprint.app_errorhandler(403)
def forbidden(error) -> tuple[str, int]:
    return render_template('error/forbidden.html'), 403


@blueprint.app_errorhandler(404)
def not_found(error) -> tuple[str, int]:
    return render_template('error/not_found.html'), 404


@blueprint.app_errorhandler(413)
def request_entity_too_large(error):
    """Send the user back to the form, with a message."""
    message = get_upload_too_large_message()

    referrer_path = get_same_host_referrer_path()
    if referrer_path is None:
        return render_template(
            'error/request_entity_too_large.html', message=message
        ), 413

    flash_error(message)
    return redirect(referrer_path)


@blueprint.app_context_processor
def inject_template_variables() -> dict[str, Any]:
    return {
        'datetime': datetime,
        'now': datetime.utcnow(),
        'today': date.today(),
        'Navigation': Navigation,
    }


@blueprint.app_template_global()
def get_turnstile_sitekey() -> str | None:
    """Return the Cloudflare Turnstile site key if Turnstile is enabled."""
    return turnstile.get_sitekey()


@blueprint.app_template_global()
def add_page_arg(args, page) -> dict[str, Any]:
    """Add the 'page' value.

    Used for pagination.
    """
    if args is None:
        args = {}

    args['page'] = page
    return args


@blueprint.before_app_request
def prepare_request_globals() -> None:
    g.app_mode = get_current_byceps_app().byceps_app_mode
