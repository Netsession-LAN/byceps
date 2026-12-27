"""
The pages of the state tables that need a tournament with a preliminary round of
the stage planner (the preliminaries page of the website): a solo
tournament of the site party, planned with a group preliminary and a
single elimination main stage, with more entrants than the main stage
takes, brought into the situation of the cell.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from types import SimpleNamespace

from byceps.services.tournament import (
    checkin_service,
    match_generation,
    registration_service,
    stage_builder_service,
    tournament_lifecycle_service,
    tournament_queries,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    StageType,
    TournamentMode,
)

from .driver_setup import TIMING
from .expectations import smallest_group_preliminary_count
from .formats import BUILDER, Core, MAIN_STAGE_SIZE, PLANNER, builder_structure
from .permission_fixtures import SITE_ROLES_WITH_TICKET
from .permission_world import CHECKIN, PLAYING, create_tournament
from .permission_world import open_checkin_window
from .state_world import _ADJUSTMENTS, _BASE_PHASE


WITH_PRELIMINARY = '[tournament with a preliminary]'
PRELIMINARY_CORE = Core(
    mode=TournamentMode.duel,
    setup=PLANNER,
    main=StageType.single_elimination,
    prelim=StageType.round_robin_groups,
    source=BUILDER,
)


# Once the check-in is over, only who checked in takes part: for the
# preliminary to be played, the entrants have checked in (otherwise
# nobody is left to play it, and the forecast drops it).
CHECKED_IN_BEFORE_DRAW = frozenset({'live_checkin_closed_not_drawn'})


def needs_preliminary(row: dict) -> bool:
    return row['variant'].endswith(WITH_PRELIMINARY)


def build_preliminary_tournament(env, situation: str):
    """A planned tournament with a group preliminary, in the situation."""
    party, admin = env.site_party, env.cast.admin
    tournament = create_tournament(party, admin, RegistrationMode.solo)
    stage_builder_service.build_stage_builder_plan(
        party.id, tournament.id, builder_structure(PRELIMINARY_CORE), TIMING,
        admin,
    ).unwrap()  # fmt: skip
    entrants = _entrants(env)
    for user in entrants:
        registration_service.register_user(party.id, tournament.id, user)
    phase = _BASE_PHASE[situation]
    if phase == CHECKIN:
        open_checkin_window(tournament)
    if phase in {CHECKIN, PLAYING}:
        tournament_lifecycle_service.publish_tournament(
            party.id, tournament.id, admin
        ).unwrap()
    if situation in CHECKED_IN_BEFORE_DRAW:
        _check_in(party, tournament, entrants)
    if phase == PLAYING:
        _generate_preliminary(party, tournament, admin)
    adjust = _ADJUSTMENTS.get(situation)
    if adjust is not None:
        adjust(SimpleNamespace(party=party), env.cast, tournament)
    return tournament


def _entrants(env) -> list:
    """Enough users with a ticket for a group preliminary."""
    cast = env.cast
    users = [cast.roles[role] for role in SITE_ROLES_WITH_TICKET]
    users += list(cast.players.values())
    count = smallest_group_preliminary_count(MAIN_STAGE_SIZE)
    assert len(users) >= count, 'too few users with a ticket'
    return users[:count]


def _check_in(party, tournament, users) -> None:
    """While the window is open (before the situation moves it)."""
    for user in users:
        checkin_service.check_in(party.id, tournament.id, user).unwrap()


def _generate_preliminary(party, tournament, admin) -> None:
    """Draw the first stage that can be drawn (the preliminary)."""
    for stage in tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    ):
        result = match_generation.generate_stage_matches(
            party.id, tournament.id, stage.id, admin
        )
        if result.is_ok():
            return
    raise AssertionError('no stage of the planned tournament could be drawn')
