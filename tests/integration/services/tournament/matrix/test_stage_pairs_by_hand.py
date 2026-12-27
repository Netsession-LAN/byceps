"""
Pairs of preliminary → main stage built by hand: an allowed pair is
created, any other pair is refused and leaves nothing behind; there are
at most two levels. The allowed pairs are the documented table
(`formats.BY_HAND_ALLOWED_PAIRS`) plus what extensions register on top of
the core's pairs.

Existing tournaments with pairs that are no longer allowed keep
working: their lifecycles run in the matrix layers.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament import stage_service, tournament_service
from byceps.services.tournament.dbmodels import DbTournamentStage
from byceps.services.tournament.engines.registry import get_stage_type_spec
from byceps.services.tournament.stage_pairs import CORE_PAIRS
from byceps.services.tournament.models import (
    RegistrationMode,
    StageFamily,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token

from .formats import (
    extension_pairs,
    FFA_MAX_PLAYERS,
    FLATOUT2_MAX_PLAYERS,
    BY_HAND_ALLOWED_PAIRS,
    BY_HAND_ONLY_PAIRS,
    short_name,
    SWISS_THRESHOLD,
)


def _pairs() -> list:
    allowed_pairs = BY_HAND_ALLOWED_PAIRS | extension_pairs()
    params = []
    for prelim in StageType:
        for main in StageType:
            family = get_stage_type_spec(prelim).family
            if get_stage_type_spec(main).family != family:
                continue
            params.append(
                pytest.param(
                    prelim,
                    main,
                    (prelim, main) in allowed_pairs,
                    id=f'{short_name(prelim)}-{short_name(main)}',
                )
            )
    return params


def test_core_pairs_are_the_documented_table():
    linked = {p for p in CORE_PAIRS if p.preliminary_type is not None}

    assert {(p.preliminary_type, p.main_type) for p in linked} == (
        BY_HAND_ALLOWED_PAIRS
    )
    assert {
        (p.preliminary_type, p.main_type) for p in linked if p.by_hand_only
    } == BY_HAND_ONLY_PAIRS


@pytest.mark.parametrize(('prelim', 'main', 'allowed'), _pairs())
def test_pair_by_hand(admin_app, party, admin_user, prelim, main, allowed):
    tournament = _create_tournament(party, admin_user, prelim)
    source = _create(party, tournament, admin_user, prelim)

    result = _create_follow_up(party, tournament, admin_user, main, source)

    if allowed:
        assert result.is_ok(), result
    else:
        assert result.is_err()
        db.session.rollback()
        assert _stage_count(tournament.id) == 1


@pytest.mark.parametrize(
    'stage_type',
    [
        StageType.single_elimination,
        StageType.ffa_single_elimination,
        StageType.ffa_flatout2_single_elimination,
    ],
    ids=short_name,
)
def test_third_level_is_refused(admin_app, party, admin_user, stage_type):
    prelim = (
        StageType.round_robin_groups
        if stage_type == StageType.single_elimination
        else stage_type
    )
    tournament = _create_tournament(party, admin_user, prelim)
    first = _create(party, tournament, admin_user, prelim)
    second = _create_follow_up(party, tournament, admin_user, stage_type, first)
    assert second.is_ok(), second

    result = _create_follow_up(
        party, tournament, admin_user, stage_type, second
    )

    assert result.is_err()
    db.session.rollback()
    assert _stage_count(tournament.id) == 2


def _create_tournament(party, admin_user, stage_type):
    mode = (
        TournamentMode.duel
        if get_stage_type_spec(stage_type).family == StageFamily.duel
        else TournamentMode.ffa
    )
    return tournament_service.create_tournament(
        party.id,
        'matrix-pairs-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='Matrix pairs',
            mode=mode,
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()


def _create_follow_up(party, tournament, admin_user, stage_type, source):
    return _create(
        party,
        tournament,
        admin_user,
        stage_type,
        {
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(source.unwrap().id)],
            'qualifier_selection_mode': 'per_stage',
            'qualifier_top_n': 4,
        },
    )


def _create(party, tournament, admin_user, stage_type, settings=None):
    """Create a stage; one with settings takes the best of another."""
    return stage_service.create_stage(
        party.id,
        tournament.id,
        stage_service.StageDetails(
            type=stage_type,
            name='Main stage' if settings else 'Preliminary',
            settings=_type_settings(stage_type) | (settings or {}),
        ),
        admin_user,
    )


def _type_settings(stage_type: StageType) -> dict:
    if stage_type == StageType.swiss:
        return {'swiss_threshold': SWISS_THRESHOLD}
    if stage_type == StageType.ffa_flatout2_single_elimination:
        return {'max_players_per_match': FLATOUT2_MAX_PLAYERS}
    if get_stage_type_spec(stage_type).family == StageFamily.ffa:
        return {'max_players_per_match': FFA_MAX_PLAYERS}
    return {}


def _stage_count(tournament_id) -> int:
    return db.session.scalar(
        select(func.count(DbTournamentStage.id)).filter_by(
            tournament_id=tournament_id
        )
    )
