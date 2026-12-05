"""
byceps.services.tournament.participant_sources
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Where the participants of a stage come from.

The setting `participant_source_mode` of a stage names its source. Each
source is a function that selects the participants; the core registers
its own (see `generation_participants`), extensions can add more. A
stage without a source, or with one that is not registered, gets the
eligible participants of the whole field.

An extension can also choose the selector for a stage, whatever its
setting says (e.g. for a stage that plays a part of the field); a
resolver returns `None` for the stages it does not decide about.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from byceps.services.party.models import PartyID
from byceps.util.result import Result

from .extensions import load_extensions
from .models import Participant, Stage, TournamentID


@dataclass(frozen=True, kw_only=True)
class ParticipantSourceRequest:
    party_id: PartyID
    tournament_id: TournamentID
    stage: Stage
    # all active participants (with a check-in, only the checked-in ones)
    all_participants: list[Participant]
    # those of them that may play in the stage
    eligible_participants: list[Participant]


ParticipantSelector = Callable[
    [ParticipantSourceRequest], Result[list[Participant], str]
]


StageSelectorResolver = Callable[[Stage], ParticipantSelector | None]


_selectors: dict[str, ParticipantSelector] = {}
_modes_keeping_order: set[str] = set()
_stage_selector_resolvers: list[StageSelectorResolver] = []


def register_participant_source(
    mode: str, selector: ParticipantSelector, *, keeps_order: bool
) -> None:
    """Make `selector` select the participants of stages with that mode.

    With `keeps_order`, the selected participants are already in seed
    order (e.g. by their ranking in a source stage); otherwise, unseeded
    participants are shuffled.
    """
    if mode in _selectors:
        raise ValueError(f'Participant source "{mode}" is already registered.')

    _selectors[mode] = selector
    if keeps_order:
        _modes_keeping_order.add(mode)


def find_participant_selector(mode: str | None) -> ParticipantSelector | None:
    """Return the selector registered for the mode, if any."""
    if not mode:
        return None

    return _selectors.get(mode)


def register_stage_selector_resolver(resolver: StageSelectorResolver) -> None:
    """Let `resolver` choose the selector for some stages."""
    if resolver not in _stage_selector_resolvers:
        _stage_selector_resolvers.append(resolver)


def find_participant_selector_for_stage(
    stage: Stage,
) -> ParticipantSelector | None:
    """Return the selector a resolver chooses for the stage, else the
    one registered for its mode, if any."""
    load_extensions()
    for resolver in _stage_selector_resolvers:
        selector = resolver(stage)
        if selector is not None:
            return selector

    return find_participant_selector(
        (stage.settings or {}).get('participant_source_mode')
    )


def does_participant_source_keep_order(mode: str | None) -> bool:
    return mode in _modes_keeping_order


def get_participant_source_modes() -> set[str]:
    return set(_selectors)
