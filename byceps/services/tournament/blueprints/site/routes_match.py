"""
byceps.services.tournament.blueprints.site.routes_match
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Match page: view, result report, chat.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import (
    abort,
    g,
    redirect,
    request,
)
from flask_babel import gettext

from byceps.services.tournament.forms import (
    MatchChatMessageForm,
    MatchScoreReportForm,
)
from byceps.services.tournament.match_chat_authz import (
    is_user_match_chat_admin,
)
from byceps.services.tournament.match_chat_service import (
    MatchChatRef,
    post_match_chat_message,
)
from byceps.services.tournament.match_queries import (
    find_match_for_tournament,
)
from byceps.services.tournament.report_refusal import get_report_refusal
from byceps.services.tournament.result_takeover import get_open_reports
from byceps.services.tournament.result_service import (
    report_result,
    ResultSubmission,
)
from byceps.services.tournament.tournament_queries import (
    get_stages_for_tournament,
)
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.framework.templating import templated
from byceps.util.views import login_required, redirect_to

from .blueprint import blueprint
from .common import (
    _get_tournament_or_404,
    build_slot_score_payload,
    format_timeline_action,
    get_main_nav_current_page_id,
)
from .match_helpers import get_or_create_idempotency_key
from .public_match_page_data import index_stages_by_id
from .routes_match_page import (
    build_activity_context,
    build_ffa_context,
    build_match_end_at,
    build_match_label,
    build_permission_context,
    build_slot_context,
    build_tab_context,
    load_match_page_data,
)
from .routes_match_view_data import get_sorted_match_slots
from .stage_filters import _is_ffa_scoring_stage, _is_flatout2_stage
from .timeline_actors import is_admin_timeline_entry


_VIEW_MATCH = '.view_match'


@blueprint.get('/<slug>/matches/<uuid:match_id>')
@templated
def view_match(slug, match_id):
    tournament = _get_tournament_or_404(slug)
    stages = get_stages_for_tournament(g.party.id, tournament.id)
    stages_by_id = index_stages_by_id(stages)
    match = find_match_for_tournament(g.party.id, tournament.id, match_id)
    if match is None:
        abort(404)

    page = load_match_page_data(tournament, match, stages, stages_by_id)
    activity_context = build_activity_context(page)
    ffa_context = build_ffa_context(page, activity_context['users_by_id'])

    return {
        'tournament': tournament,
        'match': match,
        'match_label': build_match_label(page),
        'stage': page.stage,
        **ffa_context,
        'match_end_at': build_match_end_at(page),
        **build_slot_context(page),
        **activity_context,
        'format_timeline_action': format_timeline_action,
        'is_admin_timeline_entry': is_admin_timeline_entry,
        'open_reports': get_open_reports(match.id),
        'report_form': MatchScoreReportForm(),
        'chat_form': MatchChatMessageForm(),
        **build_permission_context(page, ffa_context),
        **build_tab_context(page),
        'current_page': get_main_nav_current_page_id(),
        'current_tournament_page': 'matches',
    }


@blueprint.post('/<slug>/matches/<uuid:match_id>/report')
@login_required
def report_match_result(slug, match_id):
    tournament = _get_tournament_or_404(slug)
    form = MatchScoreReportForm(request.form)
    if not form.validate():
        flash_error(gettext('Invalid result data.'))
        return redirect_to(_VIEW_MATCH, slug=slug, match_id=match_id)

    slots = get_sorted_match_slots(match_id)
    match = find_match_for_tournament(g.party.id, tournament.id, match_id)
    rejection_message = _get_report_rejection_message(
        tournament, match, slots, form
    )
    if rejection_message is not None:
        flash_error(rejection_message)
        return redirect_to(_VIEW_MATCH, slug=slug, match_id=match_id)

    slot_1_points = form.slot_1_points.data
    slot_2_points = form.slot_2_points.data
    winner_slot = _determine_winner_slot(slots, slot_1_points, slot_2_points)
    score = build_slot_score_payload(
        slots,
        {
            slots[0].slot_no: slot_1_points,
            slots[1].slot_no: slot_2_points,
        },
    )
    idempotency_key = get_or_create_idempotency_key(form.idempotency_key.data)

    result = report_result(
        g.party.id,
        tournament.id,
        match_id,
        ResultSubmission(
            actor_user_id=g.user.id,
            idempotency_key=idempotency_key,
            winner_slot=winner_slot,
            score=score,
            ranking={},
            actor_is_admin_or_referee=False,
            admin_comment=_get_report_comment(form),
        ),
    )

    _flash_report_result(result)

    next_target = request.form.get('next')
    if _is_local_redirect_target(next_target):
        return redirect(next_target)

    return redirect_to(_VIEW_MATCH, slug=slug, match_id=match_id)


def _get_report_rejection_message(tournament, match, slots, form) -> str | None:
    if match is None:
        return gettext('Unknown match.')
    stages_by_id = index_stages_by_id(
        get_stages_for_tournament(g.party.id, tournament.id)
    )
    stage = stages_by_id.get(match.stage_id)
    refusal = get_report_refusal(tournament, stage, match.state)
    if refusal is not None:
        return refusal
    if _is_ffa_scoring_stage(stage) or _is_flatout2_stage(stage):
        return gettext('FFA results are entered in the admin area only.')

    return _get_duel_report_rejection_message(slots, form)


def _get_duel_report_rejection_message(slots, form) -> str | None:
    if len(slots) != 2:
        return gettext(
            'Reporting results with points is currently supported for duel matches only.'
        )

    if any(slot.participant_id is None for slot in slots):
        return gettext(
            'Both participants must be set before a result can be reported.'
        )

    if form.slot_1_points.data == form.slot_2_points.data:
        return gettext('A draw is not allowed. Please report a clear winner.')

    return None


def _determine_winner_slot(slots, slot_1_points, slot_2_points):
    return (
        slots[0].slot_no if slot_1_points > slot_2_points else slots[1].slot_no
    )


def _get_report_comment(form):
    return form.comment.data.strip() if form.comment.data else None


def _flash_report_result(result) -> None:
    if result.is_ok():
        flash_success(gettext('The result has been reported.'))
    else:
        flash_error(result.unwrap_err())


def _is_local_redirect_target(next_target):
    return (
        next_target
        and next_target.startswith('/')
        and not next_target.startswith('//')
    )


@blueprint.post('/<slug>/matches/<uuid:match_id>/chat')
@login_required
def post_match_chat(slug, match_id):
    tournament = _get_tournament_or_404(slug)
    form = MatchChatMessageForm(request.form)
    if not form.validate():
        flash_error(gettext('Invalid chat message.'))
        return redirect_to(_VIEW_MATCH, slug=slug, match_id=match_id)

    chat = MatchChatRef(
        party_id=g.party.id, tournament_id=tournament.id, match_id=match_id
    )
    result = post_match_chat_message(
        chat,
        g.user.id,
        form.body.data,
        actor_is_admin_or_referee=is_user_match_chat_admin(g.user, chat),
    )
    if result.is_ok():
        flash_success(gettext('The message has been sent.'))
    else:
        flash_error(result.unwrap_err())

    return redirect_to(_VIEW_MATCH, slug=slug, match_id=match_id)
