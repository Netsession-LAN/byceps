"""
The bracket shows the stage of each division in a tab of its own, with
the seeds the division was drawn with.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import re

from byceps.services.tournament import match_generation
from byceps.services.tournament.generation_participants import (
    get_stage_generation_participants,
)
from byceps.services.tournament.match_generation import (
    StageMatchGenerationOptions,
)
from byceps.services.tournament.seed_service import StageSeedChoices

from tests.helpers import http_client
from tests.integration.services.tournament.division_helpers import (
    assign,
    create_division_with_stage,
    create_tournament,
    register_players,
)
from tests.integration.services.tournament.service_test_helpers import (
    _publish,
)


def test_each_division_has_its_own_bracket_and_seeds(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    divisions = [
        create_division_with_stage(party, tournament, admin_user, name)
        for name in ('Friday', 'Saturday')
    ]
    _, participant_ids = register_players(
        party, tournament, make_user, make_ticket_category, 8
    )
    for index, participant_id in enumerate(participant_ids):
        division, _ = divisions[index // 4]
        assert assign(
            party, tournament, admin_user, participant_id, division.id
        ).is_ok()
    _publish(party.id, tournament.id, admin_user)
    for _, stage in divisions:
        _draw_seeded(party, tournament, stage, admin_user)

    url = f'http://www.acmecon.test/tournaments/{tournament.slug}/bracket'
    with http_client(site_app) as client:
        pages = [
            client.get(f'{url}?stage={stage.id}').text for _, stage in divisions
        ]

    for page, ids in zip(
        pages, (participant_ids[:4], participant_ids[4:]), strict=True
    ):
        shown = set(re.findall(r'data-participant-id="([^"]+)"', page))
        seeds = re.findall(r'tournament-bracket-seed">#(\d+)<', page)
        assert shown == {str(participant_id) for participant_id in ids}
        assert sorted(map(int, seeds)) == [1, 2, 3, 4]


def _draw_seeded(party, tournament, stage, admin_user):
    participants = get_stage_generation_participants(
        party.id, tournament.id, stage.id
    ).unwrap()
    choices = StageSeedChoices(
        auto_seed_participant_ids=[p.id for p in participants],
        manual_seed_by_participant_id={},
    )
    assert match_generation.generate_stage_matches(
        party.id,
        tournament.id,
        stage.id,
        admin_user,
        StageMatchGenerationOptions(seed_choices=choices),
    ).is_ok()
