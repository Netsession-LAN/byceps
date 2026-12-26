"""
byceps.services.tournament.stage_builder_options
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Settings that extensions add to a preliminary round type of the stage
builder (Turnierplaner).

An option is a field on the wizard step "Preliminary round", shown only
for its preliminary round type. Its value is kept in the wizard state,
reaches the stage builder as part of the planned structure, and is
turned into settings of the preliminary stage. The core registers no
option; without one, the step and the planned stages are as before.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from .extensions import load_extensions
from .models import StageType


@dataclass(frozen=True, kw_only=True)
class PreliminaryOption:
    preliminary_type: StageType
    # name of the form field and key in the wizard state
    name: str
    # returns an unbound WTForms field
    make_field: Callable[[], Any]
    description: str
    default: Any
    # (value, main stage size) -> settings of the preliminary stage
    to_settings: Callable[[Any, int], dict[str, Any]]
    # (value, preview of the plan) -> a line on the review step, or `None`
    describe: Callable[[Any, Mapping[str, Any]], str | None] | None = None


_options: list[PreliminaryOption] = []


def register_preliminary_option(option: PreliminaryOption) -> None:
    if any(existing.name == option.name for existing in _options):
        raise ValueError(
            f'Preliminary option "{option.name}" is already registered.'
        )

    _options.append(option)


def get_preliminary_options(
    preliminary_type: StageType | None = None,
) -> list[PreliminaryOption]:
    """Return the options, of one preliminary round type or of all."""
    load_extensions()
    return [
        option
        for option in _options
        if preliminary_type is None
        or option.preliminary_type == preliminary_type
    ]


def get_option_values(
    preliminary_type: StageType | None, values: Mapping[str, Any]
) -> list[tuple[PreliminaryOption, Any]]:
    """Return the options of the type with their value (or default)."""
    if preliminary_type is None:
        return []

    return [
        (option, values.get(option.name, option.default))
        for option in get_preliminary_options(preliminary_type)
    ]


def build_preliminary_option_settings(
    preliminary_type: StageType | None,
    values: Mapping[str, Any],
    main_stage_size: int,
) -> dict[str, Any]:
    settings: dict[str, Any] = {}
    for option, value in get_option_values(preliminary_type, values):
        settings.update(option.to_settings(value, main_stage_size))
    return settings


def describe_preliminary_options(
    preliminary_type: StageType | None,
    values: Mapping[str, Any],
    preview: Mapping[str, Any],
) -> list[str]:
    lines = []
    for option, value in get_option_values(preliminary_type, values):
        if option.describe is None:
            continue
        line = option.describe(value, preview)
        if line:
            lines.append(line)
    return lines
