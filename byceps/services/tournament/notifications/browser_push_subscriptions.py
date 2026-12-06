"""
byceps.services.tournament.notifications.browser_push_subscriptions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Browser push: store and disable the subscriptions of browsers.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import UserID
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .browser_push_config import (
    is_browser_push_enabled_for_party,
    is_missing_browser_push_table_error,
)
from .browser_push_endpoint import validate_push_subscription
from .dbmodels import DbTournamentBrowserPushSubscription
from .models import BrowserPushSubscriptionData, BrowserPushSubscriptionID


def upsert_browser_push_subscription(
    party_id: PartyID,
    user_id: UserID,
    subscription: BrowserPushSubscriptionData,
) -> Result[None, str]:
    if not is_browser_push_enabled_for_party(party_id):
        return Err(gettext('Browser notifications are disabled.'))

    endpoint = subscription.endpoint.strip()
    endpoint_p256dh = subscription.endpoint_p256dh.strip()
    endpoint_auth = subscription.endpoint_auth.strip()
    error = validate_push_subscription(endpoint, endpoint_p256dh, endpoint_auth)
    if error is not None:
        return Err(error)

    find_result = _find_browser_push_subscription(party_id, endpoint)
    if find_result.is_err():
        return Err(find_result.unwrap_err())

    cleaned = BrowserPushSubscriptionData(
        endpoint=endpoint,
        endpoint_p256dh=endpoint_p256dh,
        endpoint_auth=endpoint_auth,
        user_agent=_normalize_browser_push_user_agent(subscription.user_agent),
    )
    now = datetime.utcnow()
    db_subscription = find_result.unwrap()
    if db_subscription is None:
        _add_browser_push_subscription(party_id, user_id, cleaned, now)
    else:
        _refresh_browser_push_subscription(
            db_subscription, user_id, cleaned, now
        )

    db.session.commit()
    return Ok(None)


def _find_browser_push_subscription(
    party_id: PartyID, endpoint: str
) -> Result[DbTournamentBrowserPushSubscription | None, str]:
    try:
        return Ok(
            db.session.scalar(
                select(DbTournamentBrowserPushSubscription).filter_by(
                    party_id=party_id,
                    endpoint=endpoint,
                )
            )
        )
    except DBAPIError as exc:
        if is_missing_browser_push_table_error(exc):
            db.session.rollback()
            return Err(
                gettext(
                    'The tables for browser notifications are still missing.'
                )
            )
        raise


def _add_browser_push_subscription(
    party_id: PartyID,
    user_id: UserID,
    subscription: BrowserPushSubscriptionData,
    now: datetime,
) -> None:
    db_subscription = DbTournamentBrowserPushSubscription(
        BrowserPushSubscriptionID(generate_uuid7()),
        party_id,
        user_id,
        subscription.endpoint,
        subscription.endpoint_p256dh,
        subscription.endpoint_auth,
        now,
        user_agent=subscription.user_agent,
    )
    db.session.add(db_subscription)


def _refresh_browser_push_subscription(
    db_subscription: DbTournamentBrowserPushSubscription,
    user_id: UserID,
    subscription: BrowserPushSubscriptionData,
    now: datetime,
) -> None:
    db_subscription.user_id = user_id
    db_subscription.endpoint_p256dh = subscription.endpoint_p256dh
    db_subscription.endpoint_auth = subscription.endpoint_auth
    db_subscription.user_agent = subscription.user_agent
    db_subscription.enabled = True
    db_subscription.last_seen_at = now
    db_subscription.updated_at = now


def _normalize_browser_push_user_agent(user_agent: str | None) -> str | None:
    return (user_agent or '').strip()[:500] or None


def disable_browser_push_subscription(
    party_id: PartyID,
    user_id: UserID,
    *,
    endpoint: str,
) -> None:
    try:
        db_subscription = db.session.scalar(
            select(DbTournamentBrowserPushSubscription).filter_by(
                party_id=party_id,
                user_id=user_id,
                endpoint=endpoint.strip(),
            )
        )
    except DBAPIError as exc:
        if is_missing_browser_push_table_error(exc):
            db.session.rollback()
            return
        raise
    if db_subscription is None:
        return

    db_subscription.enabled = False
    db_subscription.updated_at = datetime.utcnow()
    db.session.commit()
