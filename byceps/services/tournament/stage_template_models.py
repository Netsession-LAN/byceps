"""
byceps.services.tournament.stage_template_models
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A stage template: a named tournament format that creates the stages of
a tournament without stages in one go (see `stage_templates`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Result

from .models import Stage, TournamentID, TournamentMode


@dataclass(frozen=True, kw_only=True)
class StageTemplateRequest:
    """What a template needs to create the stages of a tournament."""

    party_id: PartyID
    tournament_id: TournamentID
    participant_limit: int | None
    # the values of the template's fields; a missing value means the
    # template's default
    values: Mapping[str, Any]
    initiator: User


def _no_default_values(participant_limit: int | None) -> dict[str, Any]:
    return {}


@dataclass(frozen=True, kw_only=True)
class StageTemplate:
    key: str
    mode: TournamentMode
    label: Callable[[], str]
    description: Callable[[], str]
    # the fields the template asks for (name -> unbound WTForms field),
    # may be empty
    make_fields: Callable[[], dict[str, Any]]
    # creates the stages
    apply: Callable[[StageTemplateRequest], Result[list[Stage], str]]
    # the names of the fields shown under "Advanced" only
    advanced_fields: frozenset[str] = field(default_factory=frozenset)
    # (participant limit) -> initial values of the fields
    default_values: Callable[[int | None], dict[str, Any]] = _no_default_values
    # preselected for tournaments of its mode
    is_default: bool = False
