"""
FlatOut 2 stages without matches yet show placeholders.

The placeholder builders were called but never imported (NameError).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from types import SimpleNamespace

from byceps.services.tournament.blueprints.site import (
    stage_render_bracket_sections,
    stage_render_helpers,
)
from byceps.services.tournament.blueprints.site.match_render_data import (
    MatchLookups,
    MatchRenderData,
)
from byceps.services.tournament.models import StageType


def _flatout2_stage_without_plan():
    return SimpleNamespace(
        id='s', type=StageType.ffa_flatout2_single_elimination, settings={}
    )


def test_bracket_of_empty_flatout2_stage_does_not_fail():
    sections = (
        stage_render_bracket_sections._build_stage_public_bracket_sections(
            _flatout2_stage_without_plan(),
            [],
            MatchLookups(
                slots_by_match_id={},
                results_by_match_id={},
                participants_by_id={},
                match_labels_by_id={},
                stages_by_id={},
            ),
        )
    )

    assert sections == []


def test_match_overview_of_empty_flatout2_stage_does_not_fail():
    data = MatchRenderData(
        slots_by_match_id={},
        results_by_match_id={},
        participants_by_id={},
        users_by_id={},
        slot_scores_by_match_id={},
        match_labels_by_id={},
        skipped_match_ids=set(),
        stages_by_id={},
    )

    sections = stage_render_helpers._build_stage_public_match_sections(
        _flatout2_stage_without_plan(), [], data
    )

    assert sections == []
