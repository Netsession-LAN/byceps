"""
byceps.services.tournament.notifications.blueprints.site.routes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Subscriptions to browser push and Discord direct messages, and the
browser push service worker.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import current_app, g, jsonify, render_template, request, url_for

from byceps.services.party.models import PartyID
from byceps.services.tournament.models import TournamentID
from byceps.services.tournament.notifications.browser_push_service import (
    is_browser_push_enabled_for_party,
)
from byceps.services.tournament.notifications.browser_push_subscriptions import (
    disable_browser_push_subscription,
    upsert_browser_push_subscription,
)
from byceps.services.tournament.notifications.discord_dm_service import (
    disable_discord_dm_subscription,
    is_discord_dm_enabled_for_party,
    upsert_discord_dm_subscription,
)
from byceps.services.tournament.tournament_queries import (
    get_user_active_participation_tournament_ids,
)
from byceps.services.tournament.tournament_service import (
    get_tournaments_for_party,
)
from byceps.services.tournament.notifications.models import (
    BrowserPushSubscriptionData,
)
from byceps.services.user.models import UserID
from byceps.util.views import login_required

from .index_context import (
    has_connected_discord_account,
    parse_browser_push_subscription_payload,
)


def get_involved_party_tournament_ids(
    party_id: PartyID, user_id: UserID
) -> set[TournamentID]:
    tournament_ids = {
        tournament.id for tournament in get_tournaments_for_party(party_id)
    }
    return get_user_active_participation_tournament_ids(
        party_id,
        tournament_ids,
        user_id,
    )


def browser_push_service_worker():
    response = current_app.make_response(
        render_template('site/tournament/browser_push_sw.js')
    )
    response.mimetype = 'application/javascript'
    scope = url_for('tournament.index')
    if not scope.endswith('/'):
        scope += '/'
    response.headers['Service-Worker-Allowed'] = scope
    return response


@login_required
def browser_push_subscribe():
    if not g.party or not is_browser_push_enabled_for_party(g.party.id):
        return jsonify({'error': 'disabled'}), 403

    payload = request.get_json(silent=True) or {}
    endpoint, endpoint_p256dh, endpoint_auth = (
        parse_browser_push_subscription_payload(payload)
    )

    result = upsert_browser_push_subscription(
        g.party.id,
        g.user.id,
        BrowserPushSubscriptionData(
            endpoint=endpoint,
            endpoint_p256dh=endpoint_p256dh,
            endpoint_auth=endpoint_auth,
            user_agent=request.headers.get('User-Agent'),
        ),
    )
    if result.is_err():
        return jsonify({'error': result.unwrap_err()}), 400

    return jsonify({'ok': True})


@login_required
def browser_push_unsubscribe():
    if not g.party:
        return jsonify({'error': 'missing_party'}), 404

    payload = request.get_json(silent=True) or {}
    endpoint = str(payload.get('endpoint') or '').strip()
    if not endpoint:
        return jsonify({'error': 'missing_endpoint'}), 400

    disable_browser_push_subscription(
        g.party.id,
        g.user.id,
        endpoint=endpoint,
    )
    return jsonify({'ok': True})


@login_required
def discord_dm_subscribe():
    if not g.party or not is_discord_dm_enabled_for_party(g.party.id):
        return jsonify({'error': 'disabled'}), 403

    if not has_connected_discord_account(g.user.id):
        return jsonify({'error': 'discord_not_connected'}), 400

    involved_tournament_ids = get_involved_party_tournament_ids(
        g.party.id, g.user.id
    )
    if not involved_tournament_ids:
        return jsonify({'error': 'not_eligible'}), 403

    result = upsert_discord_dm_subscription(g.party.id, g.user.id)
    if result.is_err():
        return (
            jsonify(
                {
                    'error': 'subscribe_failed',
                    'message': result.unwrap_err(),
                }
            ),
            400,
        )

    return jsonify({'ok': True})


@login_required
def discord_dm_unsubscribe():
    if not g.party:
        return jsonify({'error': 'missing_party'}), 404

    disable_discord_dm_subscription(g.party.id, g.user.id)
    return jsonify({'ok': True})


def register_site_routes(blueprint) -> None:
    blueprint.add_url_rule(
        '/browser-push-sw.js', view_func=browser_push_service_worker
    )
    blueprint.add_url_rule(
        '/browser-push/subscribe',
        view_func=browser_push_subscribe,
        methods=['POST'],
    )
    blueprint.add_url_rule(
        '/browser-push/unsubscribe',
        view_func=browser_push_unsubscribe,
        methods=['POST'],
    )
    blueprint.add_url_rule(
        '/discord-dm/subscribe',
        view_func=discord_dm_subscribe,
        methods=['POST'],
    )
    blueprint.add_url_rule(
        '/discord-dm/unsubscribe',
        view_func=discord_dm_unsubscribe,
        methods=['POST'],
    )
