"""
Several stages added by hand, each with its own part of the field: the
bracket and the match overview show one stage per tab, and the bracket
shows the seeds a stage was drawn with.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import re

import pytest

from byceps.services.tournament import (
    match_generation,
    match_queries,
    participant_sources,
)
from byceps.services.tournament.generation_participants import (
    get_stage_generation_participants,
)
from byceps.services.tournament.match_generation import (
    StageMatchGenerationOptions,
)
from byceps.services.tournament.models import StageType
from byceps.services.tournament.seed_service import StageSeedChoices
from byceps.util.result import Ok

from tests.helpers import generate_token, http_client
from tests.integration.services.tournament.service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _make_users,
    _publish,
    _register_with_tickets,
)


SITE = 'http://www.acmecon.test/tournaments'


@pytest.fixture
def halves(monkeypatch):
    """Let stage "A" draw the first half of the field, stage "B" the
    second half (by name)."""
    monkeypatch.setattr(participant_sources, '_stage_selector_resolvers', [])

    def resolve(stage):
        if stage.name not in {'A', 'B'}:
            return None

        def select(request):
            ordered = sorted(
                request.eligible_participants, key=lambda p: p.name
            )
            half = len(ordered) // 2
            return Ok(ordered[:half] if stage.name == 'A' else ordered[half:])

        return select

    participant_sources.register_stage_selector_resolver(resolve)


def _tournament(party, admin_user, make_user, make_ticket_category, names):
    tournament = _create_solo_duel(
        party.id, admin_user, 'hand-' + generate_token().lower(), 'Cup'
    )
    stages = [
        _create_stage(
            party.id,
            tournament.id,
            admin_user,
            StageType.single_elimination,
            name,
        )
        for name in names
    ]
    users = _make_users(make_user, 'Hand', 8)
    _register_with_tickets(party.id, tournament.id, users, make_ticket_category)
    _publish(party.id, tournament.id, admin_user)
    return tournament, stages


def _draw_seeded(party, tournament, stage, admin_user):
    """Draw the stage with its participants seeded by name."""
    participants = sorted(
        get_stage_generation_participants(
            party.id, tournament.id, stage.id
        ).unwrap(),
        key=lambda p: p.name,
    )
    choices = StageSeedChoices(
        auto_seed_participant_ids=[p.id for p in participants],
        manual_seed_by_participant_id={},
    )
    result = match_generation.generate_stage_matches(
        party.id,
        tournament.id,
        stage.id,
        admin_user,
        StageMatchGenerationOptions(seed_choices=choices),
    )
    assert result.is_ok(), result
    return [p.id for p in participants]


def _get(site_app, path):
    with http_client(site_app) as client:
        return client.get(f'{SITE}/{path}', headers={'Accept-Language': 'en'})


def _ids_on(html) -> set[str]:
    return set(re.findall(r'data-participant-id="([^"]+)"', html))


def _seeds_on(html) -> list[int]:
    return sorted(
        int(seed)
        for seed in re.findall(r'tournament-bracket-seed">#(\d+)<', html)
    )


def test_bracket_shows_one_stage_per_tab(
    site_app, party, admin_user, make_user, make_ticket_category, halves
):
    tournament, (stage_a, stage_b) = _tournament(
        party, admin_user, make_user, make_ticket_category, ['A', 'B']
    )
    ids_a = _draw_seeded(party, tournament, stage_a, admin_user)
    ids_b = _draw_seeded(party, tournament, stage_b, admin_user)
    path = f'{tournament.slug}/bracket'

    default = _get(site_app, path).text
    tab_b = _get(site_app, f'{path}?stage={stage_b.id}').text

    # The current tab is no link.
    assert f'?stage={stage_b.id}' in default
    assert f'?stage={stage_a.id}' in tab_b
    assert _ids_on(default) == {str(pid) for pid in ids_a}
    assert _ids_on(tab_b) == {str(pid) for pid in ids_b}


def test_bracket_shows_the_seeds_of_the_stage(
    site_app, party, admin_user, make_user, make_ticket_category, halves
):
    tournament, (stage_a, stage_b) = _tournament(
        party, admin_user, make_user, make_ticket_category, ['A', 'B']
    )
    _draw_seeded(party, tournament, stage_a, admin_user)
    # Drawing B seeds its participants 1 to 4 and moves those of A
    # behind them in the tournament.
    _draw_seeded(party, tournament, stage_b, admin_user)
    path = f'{tournament.slug}/bracket'

    tab_a = _get(site_app, f'{path}?stage={stage_a.id}').text
    tab_b = _get(site_app, f'{path}?stage={stage_b.id}').text

    assert _seeds_on(tab_a) == [1, 2, 3, 4]
    assert _seeds_on(tab_b) == [1, 2, 3, 4]


def test_match_overview_shows_one_stage_per_tab(
    site_app, party, admin_user, make_user, make_ticket_category, halves
):
    tournament, (stage_a, stage_b) = _tournament(
        party, admin_user, make_user, make_ticket_category, ['A', 'B']
    )
    _draw_seeded(party, tournament, stage_a, admin_user)
    _draw_seeded(party, tournament, stage_b, admin_user)
    path = f'{tournament.slug}/matches'
    matches_b = {
        str(match_id)
        for match_id in _stage_match_ids(party, tournament, stage_b)
    }

    default = _get(site_app, path).text
    tab_b = _get(site_app, f'{path}?stage={stage_b.id}').text

    assert f'?stage={stage_b.id}' in default
    assert not any(match_id in default for match_id in matches_b)
    assert all(match_id in tab_b for match_id in matches_b)


def test_stage_without_matches_gets_a_tab(
    site_app, party, admin_user, make_user, make_ticket_category, halves
):
    tournament, (stage_a, _, final) = _tournament(
        party, admin_user, make_user, make_ticket_category, ['A', 'B', 'Final']
    )
    _draw_seeded(party, tournament, stage_a, admin_user)
    path = f'{tournament.slug}/bracket'

    default = _get(site_app, path).text
    tab_final = _get(site_app, f'{path}?stage={final.id}').text

    assert f'?stage={final.id}' in default
    assert not _ids_on(tab_final)
    assert 'This round has not been prepared yet.' in tab_final


def _stage_match_ids(party, tournament, stage):
    return [
        match.id
        for match in match_queries.get_matches_for_tournament(
            party.id, tournament.id
        )
        if match.stage_id == stage.id
    ]
