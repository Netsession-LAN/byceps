"""
Completeness proof N14, the remaining clock sites the classifier
counts as comparisons although their value only goes into stored
`created_at` values through constructors it cannot resolve: the logo
upload, the free-for-all stage builder, and the group stages a round
robin preliminary materializes. They run at the change of day (UTC,
as stored), one second before, at, and one second after midnight.

Target: every stamp equals the clock at the moment of the action – no
value of the day before or after.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime
from io import BytesIO

from PIL import Image
import pytest
from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    logo_sponsor_assets,
    logo_tournament_assets,
    match_generation,
    stage_builder_service,
)
from byceps.services.tournament.dbmodels import DbTournamentStage
from byceps.services.tournament.dbmodels.logo import (
    DbTournamentLogoAsset,
    DbTournamentSponsorLogoAsset,
)
from byceps.services.tournament.models import (
    LogoUpload,
    StageBuilderStructure,
    StageType,
    TournamentMode,
)

from tests.helpers import generate_token

from .proof_findings import TIME_FINDINGS
from .proof_known import assert_proof
from .state_recipes_stage_field import (
    add_field,
    FIELD,
    field_tournament,
    FLATOUT2_PLAYERS_PER_MATCH,
    MAIN_SIZE,
    NO_TIMING,
    publish,
)
from .time_boundary import at_boundary, moment, PHASES, site


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]

MIDNIGHT = datetime(2027, 3, 2, 0, 0, 0)
LOGO = site('logo_asset_files.py', '_build_db_asset')
FFA_BUILDER = site('ffa_stage_builder_plan.py', 'build_ffa_stage_builder_plan')
GROUPS = site(
    'match_generation.py', '_materialize_round_robin_builder_group_stages'
)


def _at_midnight(label: str) -> datetime:
    return moment(label, MIDNIGHT)


def _stamp_violations(label: str, stamps: list, wanted: datetime) -> list:
    if not stamps:
        return [f'{label} midnight: nothing stamped']
    return [
        f'{label} midnight: stamped {stamp}, expected {wanted}'
        for stamp in stamps
        if stamp != wanted
    ]


def _check(case_id: str, violations: list[str]) -> None:
    assert_proof(case_id, violations, TIME_FINDINGS)


def _png() -> BytesIO:
    buffer = BytesIO()
    Image.new('RGB', (8, 8)).save(buffer, 'PNG')
    buffer.seek(0)
    return buffer


# --- logo upload ------------------------------------------------------------------


def _upload_tournament_logo(env, label: str) -> None:
    logo_tournament_assets.upload_tournament_logo_image(
        env.site_party.id, env.cast.admin, _png(), label=label
    ).unwrap()


def _upload_sponsor_logo(env, label: str) -> None:
    logo_sponsor_assets.upload_sponsor_logo_image(
        env.site_party.id,
        env.cast.admin,
        LogoUpload(stream=_png(), label=label, original_filename='logo.png'),
    ).unwrap()


LOGO_KINDS = {
    'tournament': (_upload_tournament_logo, DbTournamentLogoAsset),
    'sponsor': (_upload_sponsor_logo, DbTournamentSponsorLogoAsset),
}


@pytest.mark.parametrize('kind', sorted(LOGO_KINDS))
@pytest.mark.parametrize('label', PHASES)
def test_logo_stamp_at_midnight(permission_env, kind, label):
    upload, db_class = LOGO_KINDS[kind]
    asset_label = f'Midnight {generate_token()}'
    with at_boundary(LOGO, label, _at_midnight(label)):
        upload(permission_env, asset_label)
    stamps = db.session.scalars(
        select(db_class.created_at).filter_by(label=asset_label)
    ).all()
    _check(
        f'logo_stamp.{kind}.{label}',
        _stamp_violations(label, list(stamps), _at_midnight(label)),
    )


# --- stage builder, group stages --------------------------------------------------


def _stage_stamps(tournament_id) -> dict:
    db.session.expire_all()
    stages = db.session.scalars(
        select(DbTournamentStage).filter_by(tournament_id=tournament_id)
    ).all()
    return {stage.id: stage for stage in stages}


@pytest.mark.parametrize('label', PHASES)
def test_ffa_builder_stamp_at_midnight(permission_env, label):
    env = permission_env
    tournament = field_tournament(env, TournamentMode.ffa)
    structure = StageBuilderStructure(
        main_stage_type=StageType.ffa_flatout2_single_elimination,
        main_stage_size=MAIN_SIZE,
        preliminary_type=StageType.ffa_flatout2_single_elimination,
        round_robin_builder_mode=None,
        max_players_per_match=FLATOUT2_PLAYERS_PER_MATCH,
    )
    with at_boundary(FFA_BUILDER, label, _at_midnight(label)):
        stage_builder_service.build_stage_builder_plan(
            env.site_party.id,
            tournament.id,
            structure,
            NO_TIMING,
            env.cast.admin,
        ).unwrap()
    stamps = [
        stage.created_at for stage in _stage_stamps(tournament.id).values()
    ]
    _check(
        f'ffa_builder_stamp.{label}',
        _stamp_violations(label, stamps, _at_midnight(label)),
    )


@pytest.mark.parametrize('label', PHASES)
def test_group_stages_stamp_at_midnight(
    permission_env, make_user, make_ticket_category, label
):
    env = permission_env
    tournament = field_tournament(env, TournamentMode.duel)
    structure = StageBuilderStructure(
        main_stage_type=StageType.single_elimination,
        main_stage_size=MAIN_SIZE,
        preliminary_type=StageType.round_robin_groups,
        round_robin_builder_mode='standard',
    )
    stage_builder_service.build_stage_builder_plan(
        env.site_party.id, tournament.id, structure, NO_TIMING, env.cast.admin
    ).unwrap()
    before = _stage_stamps(tournament.id)
    preliminary = next(
        stage
        for stage in before.values()
        if (stage.settings_json or {}).get('builder_role') == 'preliminary'
    )
    add_field(env, (make_user, make_ticket_category), tournament, FIELD)
    publish(env, tournament)
    with at_boundary(GROUPS, label, _at_midnight(label)):
        match_generation.generate_stage_matches(
            env.site_party.id, tournament.id, preliminary.id, env.cast.admin
        ).unwrap()
    after = _stage_stamps(tournament.id)
    wanted = _at_midnight(label)
    stamps = [after[key].created_at for key in after.keys() - before.keys()]
    # The stage no longer keeps when it was materialized (the setting
    # nobody read is gone); the new stages' stamps remain.
    violations = _stamp_violations(label, stamps, wanted)
    _check(f'group_stages_stamp.{label}', violations)
