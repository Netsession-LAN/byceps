"""
Crossing, subspaces T3 and T5: running a target cell of the state and permission tables
with another stage type than the one the cell was written for, and
writing the outcome into the result book.

The worlds of the state tables build their stage with one type per family
(`state_world_match.FAMILY_STAGE_TYPES`) and, everywhere else, a single
elimination stage. Here the family table is set to the type of the case
(T3), or every single elimination stage the world creates gets the type
of the case instead (T5). The targets stay as they are: they do not
depend on the type within a family (T3), and the actions of T5 are
those of a stage, whatever its type (`formats.rst` "Stages").

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import replace
import inspect
from pathlib import Path
import re

from _pytest.outcomes import Failed, XFailed
import pytest

from byceps.services.tournament import stage_service, tournament_service
from byceps.util.result import UnwrapError
from byceps.services.tournament.models import StageType, TournamentMode

from . import state_world_match
from .crossing_book import write_entry


TYPE_SETTINGS = {
    StageType.single_elimination: {'include_consolation_final': False},
    StageType.double_elimination: {'grand_final': 'single'},
    StageType.round_robin_groups: {'group_size': 4},
    StageType.league: {},
    StageType.swiss: {'swiss_threshold': 2},
    StageType.ffa_simple: {},
    StageType.ffa_single_elimination: {'max_players_per_match': 3},
    StageType.ffa_flatout2_single_elimination: {'max_players_per_match': 8},
}
FREE_FOR_ALL_TYPES = frozenset(
    {
        StageType.ffa_simple,
        StageType.ffa_single_elimination,
        StageType.ffa_flatout2_single_elimination,
    }
)
NOT_APPLICABLE = 'not applicable'
# The check of the site world that the two teams of a cell meet others.
WORLD_LAYOUT = 'must not play'
_UUID = re.compile(
    r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
)
MATRIX_DIRECTORY = str(Path(__file__).parent)
_TYPE_ONLY_KEYS = frozenset(
    key for settings in TYPE_SETTINGS.values() for key in settings
)


def type_settings(stage_type: StageType, grand_final: str | None) -> dict:
    """The settings of a type; double elimination with the grand final
    of the case (an option of the type)."""
    settings = dict(TYPE_SETTINGS[stage_type])
    if grand_final is not None:
        settings['grand_final'] = grand_final
    return settings


@contextmanager
def family_type(
    monkeypatch, family: str, stage_type: StageType, grand_final=None
):
    """T3: the family of a match cell is played with this type."""
    monkeypatch.setitem(
        state_world_match.FAMILY_STAGE_TYPES, family, stage_type
    )
    monkeypatch.setitem(
        state_world_match.FAMILY_SETTINGS,
        family,
        type_settings(stage_type, grand_final),
    )
    yield


@contextmanager
def single_elimination_replaced(
    monkeypatch, stage_type: StageType, grand_final=None
):
    """T5: every single elimination stage of the world gets this type;
    for a free-for-all type, the tournaments are free-for-all ones."""
    create = stage_service.create_stage
    create_tournament = tournament_service.create_tournament

    def create_tournament_in_mode(
        party_id, slug, initiator, values, *args, **kwargs
    ):
        values = replace(values, mode=TournamentMode.ffa)
        return create_tournament(
            party_id, slug, initiator, values, *args, **kwargs
        )

    def create_with_type(party_id, tournament_id, details, *args, **kwargs):
        if details.type == StageType.single_elimination:
            kept = {
                key: value
                for key, value in (details.settings or {}).items()
                if key not in _TYPE_ONLY_KEYS
            }
            details = stage_service.StageDetails(
                type=stage_type,
                name=details.name,
                settings=kept | type_settings(stage_type, grand_final),
            )
        return create(party_id, tournament_id, details, *args, **kwargs)

    monkeypatch.setattr(stage_service, 'create_stage', create_with_type)
    if stage_type in FREE_FOR_ALL_TYPES:
        monkeypatch.setattr(
            tournament_service, 'create_tournament', create_tournament_in_mode
        )
    yield


def cell_outcome(test: Callable, request, row: dict):
    """Run the test of a target cell with its fixtures; return the
    outcome, its reason, and the exception that ended the cell.

    A world of the state and permission tables that cannot be built with the type (a step
    of the set-up is refused, or the layout the world needs does not
    come about) makes the cell not applicable to the type: counted in
    the result book with the reason, not judged."""
    arguments = {
        name: row if name == 'row' else request.getfixturevalue(name)
        for name in inspect.signature(test).parameters
    }
    try:
        test(**arguments)
    except (UnwrapError, IndexError, ValueError) as exc:
        if not isinstance(exc, UnwrapError) and not _raised_by_world(exc):
            raise
        return NOT_APPLICABLE, _UUID.sub('<id>', repr(exc)), None
    except AssertionError as exc:
        if WORLD_LAYOUT in str(exc):
            return NOT_APPLICABLE, str(exc), None
        return 'violated', _UUID.sub('<id>', str(exc)), exc
    except XFailed as exc:
        return 'known', _UUID.sub('<id>', exc.msg), exc
    except Failed as exc:
        return 'violated', _UUID.sub('<id>', exc.msg), exc
    return 'ok', '', None


def _raised_by_world(exc: Exception) -> bool:
    """Whether the matrix code that builds the world raised the error
    (the layout it expects does not come about with the type), not the
    tournament system."""
    frame = exc.__traceback__
    while frame.tb_next is not None:
        frame = frame.tb_next
    return MATRIX_DIRECTORY in frame.tb_frame.f_code.co_filename


def run_cell(
    case_id: str,
    test: Callable,
    request,
    row: dict,
    premise: Callable[[str], tuple[str, str] | None] = lambda _: None,
) -> None:
    """Run a target cell, write the outcome into the result book, and end
    the test the way the cell ended. `premise` judges a violation the
    type explains (T5): the outcome it gives and why."""
    outcome, reason, exc = cell_outcome(test, request, row)
    judged = premise(reason) if outcome == 'violated' else None
    if judged is not None:
        outcome, why = judged
        reason, exc = f'{why}: {reason}', None
    shown = f'{outcome}: {reason}'[:300] if reason else outcome
    write_entry(case_id, shown, {'outcome': outcome, 'reason': reason})
    if exc is not None:
        raise exc
    if outcome == NOT_APPLICABLE:
        pytest.skip(f'{NOT_APPLICABLE}: {reason}')
