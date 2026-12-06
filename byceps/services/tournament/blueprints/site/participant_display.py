"""
byceps.services.tournament.blueprints.site.participant_display
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Names and images of participants in public match views.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext


def build_match_overview_slot_data(
    slot,
    winner_slot: int | None,
    users_by_id,
) -> dict:
    if slot is None:
        return _build_open_slot_data()

    participant = slot.get('participant')
    is_bye = bool(slot.get('is_bye'))
    image_url, image_alt = get_participant_image(participant, users_by_id)
    name = _get_slot_name(participant, is_bye)

    return {
        'name': name,
        'image_url': image_url,
        'image_alt': image_alt,
        'show_avatar': not is_bye,
        'is_bye': is_bye,
        'is_winner': winner_slot is not None and slot['slot_no'] == winner_slot,
    }


def _build_open_slot_data() -> dict:
    return {
        'name': gettext('TBD'),
        'image_url': None,
        'image_alt': None,
        'show_avatar': True,
        'is_bye': False,
        'is_winner': False,
    }


def get_participant_image(
    participant, users_by_id
) -> tuple[str | None, str | None]:
    if _has_team_logo(participant):
        return participant.logo_url, gettext('Team logo')

    if participant and participant.user_id is not None:
        return _get_user_avatar(participant.user_id, users_by_id)

    return None, None


def _has_team_logo(participant) -> bool:
    return bool(
        participant
        and participant.type.value == 'team'
        and participant.logo_url
    )


def _get_user_avatar(user_id, users_by_id) -> tuple[str | None, str | None]:
    user = users_by_id.get(user_id)
    if user is not None and user.avatar_url:
        return user.avatar_url, gettext('Avatar')
    return None, None


def _get_slot_name(participant, is_bye: bool) -> str:
    if is_bye:
        return gettext('Bye')
    if participant is None:
        return gettext('TBD')
    return participant.name
