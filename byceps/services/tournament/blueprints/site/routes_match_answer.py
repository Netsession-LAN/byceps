"""
byceps.services.tournament.blueprints.site.routes_match_answer
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Match page: the opponent confirms or contests a reported result.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import g, request
from flask_babel import gettext

from byceps.services.tournament.result_contest import contest_completed_result
from byceps.services.tournament.result_answer import (
    confirm_reported_result,
    contest_reported_result,
    ResultAnswer,
)
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.views import login_required, redirect_to

from .blueprint import blueprint
from .common import _get_tournament_or_404


_VIEW_MATCH = '.view_match'


@blueprint.post('/<slug>/matches/<uuid:match_id>/report/confirm')
@login_required
def confirm_match_result(slug, match_id):
    tournament = _get_tournament_or_404(slug)

    result = confirm_reported_result(
        g.party.id, tournament.id, match_id, _get_answer()
    )
    if result.is_ok():
        flash_success(gettext('The result has been confirmed.'))
    else:
        flash_error(result.unwrap_err())

    return redirect_to(_VIEW_MATCH, slug=slug, match_id=match_id)


@blueprint.post('/<slug>/matches/<uuid:match_id>/report/contest')
@login_required
def contest_match_result(slug, match_id):
    tournament = _get_tournament_or_404(slug)

    result = contest_reported_result(
        g.party.id,
        tournament.id,
        match_id,
        _get_answer(),
        request.form.get('reason', ''),
    )
    if result.is_ok():
        flash_success(
            gettext(
                'The result has been contested. The tournament admins decide.'
            )
        )
    else:
        flash_error(result.unwrap_err())

    return redirect_to(_VIEW_MATCH, slug=slug, match_id=match_id)


@blueprint.post('/<slug>/matches/<uuid:match_id>/result/contest')
@login_required
def contest_completed_match_result(slug, match_id):
    tournament = _get_tournament_or_404(slug)

    result = contest_completed_result(
        g.party.id,
        tournament.id,
        match_id,
        g.user.id,
        request.form.get('reason', ''),
    )
    if result.is_ok():
        flash_success(
            gettext(
                'The result has been contested. The tournament admins decide.'
            )
        )
    else:
        flash_error(result.unwrap_err())

    return redirect_to(_VIEW_MATCH, slug=slug, match_id=match_id)


def _get_answer() -> ResultAnswer:
    try:
        lock_version = int(request.form.get('lock_version', ''))
    except ValueError:
        lock_version = -1
    return ResultAnswer(actor_user_id=g.user.id, lock_version=lock_version)
