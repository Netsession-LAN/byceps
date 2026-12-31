"""
byceps.services.tournament.notifications.browser_push_outbox_message
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Browser push message payloads: title, body, link, tag and match label.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from flask_babel import gettext, lazy_gettext

from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.flatout2_races import (
    build_flatout2_first_race_summary,
)

from .browser_push_outbox_match_label import (
    build_browser_push_match_label,
)
from .dbmodels import DbTournamentNotification
from .notification_sender import build_browser_push_logo_urls


_FIXED_BODIES_BY_KIND: dict[str, Any] = {
    'tournament_live': lazy_gettext('Tournament is now live.'),
    'tournament_closed': lazy_gettext('Tournament has finished.'),
    'tournament_canceled': lazy_gettext('Tournament has been canceled.'),
    'checkin_open': (
        lazy_gettext(
            'Check-in is open – check in now (for teams: the captain).'
        )
    ),
}

# kind -> (body with `%(match_label)s`, body without a match label)
_MATCH_LABEL_BODIES_BY_KIND: dict[str, tuple[Any, Any]] = {
    'match_ready': (
        lazy_gettext('%(match_label)s is ready.'),
        lazy_gettext('Your match is ready.'),
    ),
    'result_submitted': (
        lazy_gettext('%(match_label)s: A result has been submitted.'),
        lazy_gettext('A result has been submitted for your match.'),
    ),
    'schedule_changed': (
        lazy_gettext('%(match_label)s: The match time has been changed.'),
        lazy_gettext('The match time has been changed.'),
    ),
    'dispute_opened': (
        lazy_gettext('%(match_label)s: A dispute has been opened.'),
        lazy_gettext('A dispute has been opened for your match.'),
    ),
}

_DEFAULT_BODY = lazy_gettext('There is a new update.')


def build_browser_push_message_payload(
    db_tournament: DbTournament,
    db_notification: DbTournamentNotification,
) -> dict[str, Any]:
    payload = dict(db_notification.payload_json or {})
    kind = db_notification.kind
    match_label = build_browser_push_match_label(payload)
    title = str(payload.get('title') or '').strip() or db_tournament.title

    body = _build_browser_push_body(kind, payload, match_label)

    url = _get_browser_push_url(payload, db_tournament)

    tag_suffix, renotify = _get_browser_push_tag_suffix_and_renotify(
        kind, payload, db_tournament, db_notification
    )

    icon_url, image_url = build_browser_push_logo_urls(db_tournament)
    return {
        'title': title,
        'body': body[:180],
        'url': url,
        'tag': f'tournament-{kind}-{tag_suffix}',
        'renotify': renotify,
        'icon': icon_url,
        'image': image_url,
    }


def _get_browser_push_url(
    payload: dict[str, Any], db_tournament: DbTournament
) -> str:
    url = payload.get('url')
    if not isinstance(url, str) or not url:
        url = f'/tournaments/{db_tournament.slug}'
    return url


def _get_browser_push_tag_suffix_and_renotify(
    kind: str,
    payload: dict[str, Any],
    db_tournament: DbTournament,
    db_notification: DbTournamentNotification,
) -> tuple[Any, bool]:
    if kind == 'manual_announcement':
        return db_notification.id, True

    tag_suffix = (
        payload.get('match_id') or payload.get('slug') or db_tournament.id
    )
    # A reminder replaces the earlier notification about the match, but
    # alerts again.
    return tag_suffix, bool(payload.get('reminder'))


def _build_browser_push_body(
    kind: str, payload: dict[str, Any], match_label: str | None
) -> str:
    fixed_body = _FIXED_BODIES_BY_KIND.get(kind)
    if fixed_body is not None:
        return str(fixed_body)

    match_label_bodies = _MATCH_LABEL_BODIES_BY_KIND.get(kind)
    if match_label_bodies is not None:
        with_label, without_label = match_label_bodies
        return (
            str(with_label) % {'match_label': match_label}
            if match_label
            else str(without_label)
        )

    build_body = _PAYLOAD_BODY_BUILDERS_BY_KIND.get(kind)
    if build_body is None:
        return str(_DEFAULT_BODY)

    return build_body(payload, match_label)


def _build_browser_push_manual_announcement_body(
    payload: dict[str, Any], match_label: str | None
) -> str:
    return str(payload.get('body') or '').strip() or gettext(
        'There is a new tournament update.'
    )


def _build_browser_push_flatout2_host_body(
    payload: dict[str, Any], match_label: str | None
) -> str:
    first_race_summary = build_flatout2_first_race_summary(payload)
    base_body = (
        gettext(
            'You have been selected as host for %(match_label)s.',
            match_label=match_label,
        )
        if match_label
        else gettext('You have been selected as host for a match.')
    )
    return (
        f'{base_body} {first_race_summary}' if first_race_summary else base_body
    )


def _build_browser_push_chat_body(
    payload: dict[str, Any], match_label: str | None
) -> str:
    body_preview = str(payload.get('body_preview') or '').strip()
    if not body_preview:
        return _build_browser_push_empty_chat_body(match_label)

    if match_label:
        return gettext(
            '%(match_label)s: New message - %(body_preview)s',
            match_label=match_label,
            body_preview=body_preview,
        )

    return gettext(
        'New match message: %(body_preview)s',
        body_preview=body_preview,
    )


def _build_browser_push_waitlist_released_body(
    payload: dict[str, Any], match_label: str | None
) -> str:
    return gettext(
        'The tournament %(title)s has been drawn. '
        'Unfortunately, no place has become free for you.',
        title=str(payload.get('tournament_title') or ''),
    )


def _build_browser_push_empty_chat_body(match_label: str | None) -> str:
    if match_label:
        return gettext(
            '%(match_label)s: New match message.',
            match_label=match_label,
        )

    return gettext('New match message.')


_PAYLOAD_BODY_BUILDERS_BY_KIND: dict[
    str, Callable[[dict[str, Any], str | None], str]
] = {
    'manual_announcement': _build_browser_push_manual_announcement_body,
    'flatout2_host_assigned': _build_browser_push_flatout2_host_body,
    'chat_message_posted': _build_browser_push_chat_body,
    'waitlist_released': _build_browser_push_waitlist_released_body,
}
