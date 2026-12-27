"""
The generator of the matrix, and the invalid combinations: they are
refused with an error and leave nothing behind.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament import (
    stage_builder_service,
    stage_service,
    tournament_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentStage,
)
from byceps.services.tournament.models import RegistrationMode
from byceps.services.tournament.stage_builder_limits import (
    get_participant_limit_error,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token

from .cases import (
    is_allowed,
    layer_a_cases,
    layer_b_cases,
    layer_c_cases,
    switch_parameters,
)
from .covering import build_covering_rows, count_uncovered
from .driver_setup import TIMING
from .expectations import is_plan_without_preliminary, PARTICIPANT_LIMITS
from .formats import (
    builder_structure,
    extension_pairs,
    invalid_verdicts,
    MAIN_STAGE_SIZE,
    PLANNER,
    valid_cores,
)
from .overview import OVERVIEW_FILE, render_overview


def test_every_core_is_valid_and_unique():
    ids = [core.id for core in valid_cores()]

    assert len(ids) == len(set(ids))


def test_case_ids_are_unique():
    for cases in (layer_a_cases(), layer_b_cases()):
        ids = [case.id for case in cases]
        assert len(ids) == len(set(ids))


def test_layer_b_covers_every_allowed_pair():
    rows = [
        {'core': case.core, **vars(case.switches)} for case in layer_b_cases()
    ]

    assert count_uncovered(rows, switch_parameters(), 2, is_allowed) == 0
    assert all(is_allowed(row) for row in rows)


def test_covering_rows_are_deterministic():
    first = build_covering_rows(switch_parameters(), 2, is_allowed)
    second = build_covering_rows(switch_parameters(), 2, is_allowed)

    assert first == second


@pytest.mark.tournament_matrix_nightly
def test_layer_c_covers_every_allowed_triple():
    rows = [
        {'core': case.core, **vars(case.switches)} for case in layer_c_cases()
    ]

    assert count_uncovered(rows, switch_parameters(), 3, is_allowed) == 0


def test_overview_lists_every_combination():
    text = render_overview(with_layer_c=False)

    for verdict in invalid_verdicts():
        assert f'`{verdict.core.id}`' in text
    for core in valid_cores():
        assert f'`{core.id}`' in text


def test_overview_file_is_current():
    """The table of all combinations in the package is the one the
    generator gives (renew it with `overview.py`). It lists the core
    alone, so it is compared only where no extension adds stage pairs."""
    if extension_pairs():
        pytest.skip('extensions add stage pairs; the file lists the core')
    assert OVERVIEW_FILE.read_text(encoding='utf-8') == render_overview()


@pytest.mark.parametrize(
    'verdict', invalid_verdicts(), ids=lambda verdict: verdict.core.id
)
def test_invalid_combination_is_refused_and_leaves_nothing(
    admin_app, party, admin_user, verdict
):
    core = verdict.core
    tournament = tournament_service.create_tournament(
        party.id,
        'matrix-invalid-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='Matrix invalid',
            mode=core.mode,
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()

    if core.setup == PLANNER:
        result = stage_builder_service.build_stage_builder_plan(
            party.id, tournament.id, builder_structure(core), TIMING, admin_user
        )
    else:
        result = stage_service.create_stage(
            party.id,
            tournament.id,
            stage_service.StageDetails(type=core.main, name='X', settings={}),
            admin_user,
        )

    assert result.is_err()
    assert not db.session.new  # nothing waits for a later commit
    db.session.rollback()
    assert _count(DbTournamentStage, tournament.id) == 0
    assert _count(DbTournamentMatch, tournament.id) == 0


@pytest.mark.parametrize(
    'core',
    [core for core in valid_cores() if is_plan_without_preliminary(core)],
    ids=lambda core: core.id,
)
def test_plan_without_preliminary_refuses_a_larger_limit(
    admin_app, party, admin_user, core
):
    """A plan without a preliminary is refused if the
    participant limit is above the main stage, for that reason;
    nothing is left behind. At the main stage size, that reason does
    not apply (an FFA plan may still wait for participants)."""
    above = min(
        limit for limit in PARTICIPANT_LIMITS if limit > MAIN_STAGE_SIZE
    )
    for limit, accepted in ((above, False), (MAIN_STAGE_SIZE, True)):
        tournament = tournament_service.create_tournament(
            party.id,
            'matrix-limit-' + generate_token().lower(),
            admin_user,
            TournamentFieldValues(
                title='Matrix limit',
                mode=core.mode,
                registration_mode=RegistrationMode.solo,
                participant_limit=limit,
            ),
        ).unwrap()

        structure = builder_structure(core)
        result = stage_builder_service.build_stage_builder_plan(
            party.id, tournament.id, structure, TIMING, admin_user
        )

        limit_error = get_participant_limit_error(limit, structure)
        error = result.unwrap_err() if result.is_err() else None
        if accepted:
            assert limit_error is None
            assert error is None or limit_error != error
        else:
            assert limit_error is not None
            assert error == limit_error
            db.session.rollback()
            assert _count(DbTournamentStage, tournament.id) == 0


def _count(model, tournament_id) -> int:
    return db.session.scalar(
        select(func.count(model.id)).filter_by(tournament_id=tournament_id)
    )
