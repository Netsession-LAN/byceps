"""
byceps.services.tournament.blueprints.admin.wizard_helpers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask import session

from .route_config import STAGE_BUILDER_WIZARD_SESSION_KEY


def get_stage_builder_wizard_state(party_id: str, tournament_id: str) -> dict:
    all_states = dict(session.get(STAGE_BUILDER_WIZARD_SESSION_KEY, {}))
    party_states = all_states.get(str(party_id), {})
    if not isinstance(party_states, dict):
        return {}

    state = party_states.get(str(tournament_id), {})
    return dict(state) if isinstance(state, dict) else {}


def set_stage_builder_wizard_state(
    party_id: str, tournament_id: str, state: dict
) -> None:
    all_states = dict(session.get(STAGE_BUILDER_WIZARD_SESSION_KEY, {}))
    party_states = dict(all_states.get(str(party_id), {}))
    party_states[str(tournament_id)] = state
    all_states[str(party_id)] = party_states
    session[STAGE_BUILDER_WIZARD_SESSION_KEY] = all_states
    session.modified = True


def clear_stage_builder_wizard_state(party_id: str, tournament_id: str) -> None:
    all_states = dict(session.get(STAGE_BUILDER_WIZARD_SESSION_KEY, {}))
    party_states = dict(all_states.get(str(party_id), {}))
    party_states.pop(str(tournament_id), None)
    if party_states:
        all_states[str(party_id)] = party_states
    else:
        all_states.pop(str(party_id), None)
    session[STAGE_BUILDER_WIZARD_SESSION_KEY] = all_states
    session.modified = True


def serialize_datetime_local(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.strftime('%Y-%m-%dT%H:%M')


def deserialize_datetime_local(value: str | None) -> datetime | None:
    if not value:
        return None

    try:
        return datetime.strptime(value, '%Y-%m-%dT%H:%M')
    except ValueError:
        return None
