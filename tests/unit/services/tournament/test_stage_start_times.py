"""
The first round of a stage starts with the tournament, unless an
extension names another start.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime
from types import SimpleNamespace as NS

from byceps.services.tournament import stage_start_times


TOURNAMENT_START = datetime(2026, 12, 27, 10, 0)
OTHER_START = datetime(2026, 12, 28, 14, 0)


def test_without_resolver_a_stage_starts_with_the_tournament(monkeypatch):
    monkeypatch.setattr(stage_start_times, '_resolvers', [])
    tournament = NS(starts_at=TOURNAMENT_START)

    assert (
        stage_start_times.get_stage_starts_at(tournament, NS(id=1))
        == TOURNAMENT_START
    )


def test_resolver_names_the_start_of_its_stages(monkeypatch):
    monkeypatch.setattr(stage_start_times, '_resolvers', [])
    tournament = NS(starts_at=TOURNAMENT_START)

    def resolver(tournament, stage):
        return OTHER_START if stage.id == 2 else None

    stage_start_times.register_stage_start_resolver(resolver)
    stage_start_times.register_stage_start_resolver(resolver)

    assert stage_start_times._resolvers == [resolver]
    assert (
        stage_start_times.get_stage_starts_at(tournament, NS(id=2))
        == OTHER_START
    )
    assert (
        stage_start_times.get_stage_starts_at(tournament, NS(id=1))
        == TOURNAMENT_START
    )
