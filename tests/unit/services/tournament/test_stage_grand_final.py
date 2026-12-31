"""
The grand final option of double elimination stages: generating the
expected brackets.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import hashlib
import json
from uuid import UUID

import pytest

from byceps.services.tournament.engines.registry import find_stage_engine
from byceps.services.tournament.enum_labels import stage_display_name
from byceps.services.tournament.gen_preview_titles import (
    build_generation_preview_round_titles_by_round_no,
)
from byceps.services.tournament.models import (
    GrandFinal,
    Stage,
    StageID,
    StageStatus,
    StageType,
    TournamentID,
)
from byceps.services.tournament.stage_grand_final import (
    get_grand_final,
    has_double_grand_final,
)
from byceps.services.tournament.stage_settings_merge import (
    is_structural_change,
)


# Number of matches and checksum of the match structure (matches, slots,
# sources, states, round titles) per grand final option and number of
# participants.
EXPECTED_BRACKETS = {
    ('single', 2): (2, 'a6dcd500f16b2e35'),
    ('single', 3): (6, '1d47debe4b977564'),
    ('single', 4): (6, '4a440c378513f033'),
    ('single', 5): (14, 'faa9915e7c46b3ed'),
    ('single', 6): (14, '08ee56dae5ffa2ed'),
    ('single', 7): (14, '98a9a69e9786a18b'),
    ('single', 8): (14, '00d10a5b67669736'),
    ('single', 9): (30, '81f275d01f1a2d01'),
    ('single', 12): (30, '6dc1268aa5962e72'),
    ('single', 13): (30, '7eedd6ede1897f41'),
    ('single', 16): (30, '9ee0f1f1a8b2bfcd'),
    ('single', 17): (62, 'ae33ecba35f5e3db'),
    ('single', 32): (62, '801bce05441ae120'),
    ('double', 2): (3, '3a6b2061f6bfdf55'),
    ('double', 3): (7, '38f3c06df4cce223'),
    ('double', 4): (7, 'ee04159f7b42b396'),
    ('double', 5): (15, '2e2042bb56214812'),
    ('double', 6): (15, 'fdd1f6c88a850ab2'),
    ('double', 7): (15, '2020151374da644a'),
    ('double', 8): (15, '7f3b736ee3502869'),
    ('double', 9): (31, '74f96006ae5301e2'),
    ('double', 12): (31, '0f97e13e51896dab'),
    ('double', 13): (31, '13f007402ed51b65'),
    ('double', 16): (31, '702695cffee669a9'),
    ('double', 17): (63, '248c00bbda40e56f'),
    ('double', 32): (63, 'fbc6d51b887be26e'),
}


def _stage(settings: dict, stage_type=StageType.double_elimination) -> Stage:
    return Stage(
        id=StageID(UUID(int=999)),
        tournament_id=TournamentID(UUID(int=998)),
        order_no=1,
        type=stage_type,
        name='Stage',
        settings=settings,
        status=StageStatus.draft,
    )


def _bracket_checksum(stage: Stage, participant_count: int) -> tuple[int, str]:
    participant_ids = [UUID(int=i + 1) for i in range(participant_count)]
    index_by_participant_id = {
        participant_id: index
        for index, participant_id in enumerate(participant_ids)
    }
    engine = find_stage_engine(stage.type)
    specs = engine.generate(stage, participant_ids).unwrap()
    structure = {
        'matches': [
            {
                'round_no': spec.round_no,
                'match_no': spec.match_no,
                'state': spec.state,
                'slots': [
                    [
                        slot.slot_no,
                        index_by_participant_id.get(slot.participant_id),
                        slot.source_match_no,
                        slot.source_outcome,
                    ]
                    for slot in spec.slots
                ],
            }
            for spec in specs
        ],
        'round_titles': {
            str(round_no): title
            for round_no, title in sorted(
                build_generation_preview_round_titles_by_round_no(
                    stage, specs
                ).items()
            )
        },
    }
    blob = json.dumps(structure, sort_keys=True, separators=(',', ':'))
    return len(specs), hashlib.sha256(blob.encode()).hexdigest()[:16]


@pytest.mark.parametrize(
    ('grand_final', 'participant_count'), EXPECTED_BRACKETS
)
def test_grand_final_option_generates_the_expected_brackets(
    grand_final, participant_count
):
    stage = _stage({'grand_final': grand_final})

    assert (
        _bracket_checksum(stage, participant_count)
        == EXPECTED_BRACKETS[(grand_final, participant_count)]
    )


@pytest.mark.parametrize('participant_count', [4, 5, 8, 13, 16])
def test_unset_option_generates_the_single_grand_final_bracket(
    participant_count,
):
    assert (
        _bracket_checksum(_stage({}), participant_count)
        == EXPECTED_BRACKETS[('single', participant_count)]
    )


@pytest.mark.parametrize(
    ('settings', 'expected'),
    [
        (None, GrandFinal.single),
        ({}, GrandFinal.single),
        ({'grand_final': 'single'}, GrandFinal.single),
        ({'grand_final': 'double'}, GrandFinal.double),
        ({'grand_final': 'none'}, GrandFinal.single),
        ({'grand_final': None}, GrandFinal.single),
    ],
)
def test_get_grand_final(settings, expected):
    assert get_grand_final(settings) == expected


@pytest.mark.parametrize(
    ('stage', 'expected'),
    [
        (None, False),
        (_stage({}), False),
        (_stage({'grand_final': 'single'}), False),
        (_stage({'grand_final': 'double'}), True),
        (
            _stage({'grand_final': 'double'}, StageType.single_elimination),
            False,
        ),
    ],
)
def test_has_double_grand_final(stage, expected):
    assert has_double_grand_final(stage) == expected


def test_stage_display_name():
    assert (
        stage_display_name(_stage({'grand_final': 'double'}))
        == 'Double Elimination + Double Grand Final'
    )
    assert stage_display_name(_stage({})) == 'Double Elimination'
    assert stage_display_name(None) == '-'


@pytest.mark.parametrize(
    ('existing', 'merged', 'expected'),
    [
        ({}, {'grand_final': 'single'}, False),
        ({'grand_final': 'single'}, {}, False),
        ({}, {'grand_final': 'double'}, True),
        ({'grand_final': 'double'}, {'grand_final': 'single'}, True),
        ({'grand_final': 'double'}, {'grand_final': 'double'}, False),
    ],
)
def test_grand_final_change_is_structural(existing, merged, expected):
    assert (
        is_structural_change(existing, merged, type_changed=False) == expected
    )
