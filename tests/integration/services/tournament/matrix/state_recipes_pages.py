"""
The requests of the state table "pages × situation": which address,
user and tournament a reading page is called with, and the world of
the situation it is called in (shared by all cells of the situation).

A page is called for every tournament it can show; pages of a stage go
to the team tournament (it has a stage in every situation). A tab of
the tournament page is a variant of the page (`?tab=…`). Website pages are read anonymously, except the team pages of
the captain and the team creation form (a user with a ticket who has
not entered).

What the world adds to the situation of `state_world.py`:

- in a draft, the team tournament gets an (empty) stage;
- both tournaments use a rule template of the party (rules page);
-   in "draft, check-in window open" the registration is still open
    (the target tables treat it so; `state_world.py` lets the deadline
    pass, see the report);
-   match pages need a match: where the situation has none yet (draft,
    and live before the draw), the solo tournament of a world of its own
    is drawn with the check-in times cleared for the moment and written
    back afterwards.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    match_generation,
    stage_service,
    tournament_queries,
    tournament_rule_template_service,
)
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.models import StageType
from byceps.services.tournament.result_report_mode import (
    RESULT_REPORT_MODE_BOTH_MUST_CONFIRM,
)


from .permission_objects import party_objects, prize_id
from .permission_requests import STATIC_FILES, Call, build_url
from .permission_world import match_of
from .state_recipes_pages_preliminary import (
    WITH_PRELIMINARY,
    build_preliminary_tournament,
    needs_preliminary,
)
from .state_world import (
    DRAFT_SITUATIONS,
    ENDED,
    as_draft,
    build_situation,
    write_fields,
    write_times,
)


APP_PREFIXES = {'admin': 'tournament_admin.', 'site': 'tournament.', 'api': 'v1.'}  # fmt: skip
# situations in which the solo tournament has no match yet
UNDRAWN_SITUATIONS = frozenset(
    {
        *DRAFT_SITUATIONS,
        'live_before_checkin',
        'live_checkin_open',
        'live_checkin_closed_not_drawn',
    }
)
MATCH_PAGES = frozenset({'admin.match_view', 'site.view_match'})
SOLO_PAGES = frozenset({'match_view', 'view_match', 'view_player'})
TEAM_PAGES = frozenset(
    {'view_team', 'edit_team', 'create_team_form', 'stage_update_form'}
)
# the seeding tab shows a stage: the team tournament's
STAGE_TAB = 'tab=seeding'

SITE_USERS = {'edit_team': 'captain', 'create_team_form': 'ticket_not_in_tournament'}  # fmt: skip


@dataclass(frozen=True, kw_only=True)
class PageWorld:
    world: object  # `SiteWorld`
    stages: dict  # tournament ID → stage ID
    prizes: dict  # tournament ID → prize ID
    objects: dict  # party objects (category, rule template, logos)


@dataclass(frozen=True, kw_only=True)
class Page:
    app: str
    endpoint: str
    user: object | None
    calls: list  # (tournament or `None`, `Call`)
    prepare: list = field(default_factory=list)  # calls before, same session


# --- worlds -------------------------------------------------------------------


def page_world(env, row: dict) -> PageWorld:
    situation = row['state']
    drawn = row['action'] in MATCH_PAGES and situation in UNDRAWN_SITUATIONS
    key = f'state-pages-{situation}' + ('-drawn' if drawn else '')
    if key not in env.shared:
        env.shared[key] = _build_page_world(env, situation, drawn=drawn)
    return env.shared[key]


def _build_page_world(env, situation: str, *, drawn: bool) -> PageWorld:
    admin = env.cast.admin
    world = build_situation(env.site_party, env.cast, situation)
    tournaments = (world.solo, world.team)
    if situation in DRAFT_SITUATIONS:
        _create_stage(world.party, world.team, admin)
    if situation == 'draft_checkin_open':
        for tournament in tournaments:
            write_times(tournament, registration_deadline=1, roster_lock_at=2)
    if drawn:
        _draw_solo(world, admin)
    objects = _party_objects(env, world.party)
    for tournament in tournaments:
        write_fields(tournament, rules_page_slug=objects['rules_slug'])
    return PageWorld(
        world=world,
        stages={t.id: _stage_ids(world.party, t) for t in tournaments},
        prizes={t.id: _prize_id(t) for t in tournaments},
        objects=objects,
    )


def _prize_id(tournament):
    with as_draft(tournament, only=ENDED):
        return prize_id(tournament)


def _party_objects(env, party) -> dict:
    if 'state-pages-objects' not in env.shared:
        objects = party_objects(party, env.cast.admin)
        template = tournament_rule_template_service.find_tournament_rule_template(
            objects['rule_template_id']
        )  # fmt: skip
        env.shared['state-pages-objects'] = {
            **objects,
            'rules_slug': template.slug,
        }
    return env.shared['state-pages-objects']


def _create_stage(party, tournament, admin) -> None:
    stage_service.create_stage(
        party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination,
            name='Stage',
            settings={
                'result_report_mode': RESULT_REPORT_MODE_BOTH_MUST_CONFIRM
            },
        ),
        admin,
    ).unwrap()


def _stage_ids(party, tournament) -> list:
    stages = tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    )
    return [stage.id for stage in stages]


def _draw_solo(world, admin) -> None:
    """Draw the solo tournament; the check-in times are cleared for the
    draw (it waits for the end of the check-in) and written back."""
    tournament = world.solo
    times = db.session.execute(
        select(
            DbTournament.checkin_open_at, DbTournament.checkin_close_at
        ).filter_by(id=tournament.id)
    ).one()
    if not _stage_ids(world.party, tournament):
        _create_stage(world.party, tournament, admin)
    write_fields(tournament, checkin_open_at=None, checkin_close_at=None)
    (stage_id,) = _stage_ids(world.party, tournament)
    match_generation.generate_stage_matches(
        world.party.id, tournament.id, stage_id, admin
    ).unwrap()
    write_fields(
        tournament, checkin_open_at=times[0], checkin_close_at=times[1]
    )
    world.matches['solo'] = match_of(
        world.party, tournament, world.participant_ids['S']
    )


# --- requests -----------------------------------------------------------------


def page_of(env, row: dict, page_world: PageWorld) -> Page:
    app, short = row['action'].split('.', 1)
    endpoint = APP_PREFIXES[app] + short
    if needs_preliminary(row):
        return _preliminary_page(env, row, app, endpoint)
    calls = [
        (tournament, _call(env, app, row['variant'], _values(page_world, tournament, endpoint)))
        for tournament in _tournaments(page_world.world, row['variant'], short)
    ]  # fmt: skip
    return Page(
        app=app, endpoint=endpoint, user=_user(env, app, short), calls=calls
    )


def _preliminary_page(env, row: dict, app: str, endpoint: str) -> Page:
    key = 'state-pages-preliminary-' + row['state']
    if key not in env.shared:
        env.shared[key] = build_preliminary_tournament(env, row['state'])
    tournament = env.shared[key]
    rule = row['variant'].removesuffix(WITH_PRELIMINARY).strip()
    call = _call(env, app, rule, {'slug': tournament.slug})
    return Page(
        app=app, endpoint=endpoint, user=None, calls=[(tournament, call)],
        prepare=[],
    )  # fmt: skip


def _tournaments(world, variant: str, short: str) -> list:
    if '<slug>' not in variant and '<uuid:tournament_id>' not in variant:
        return [None]
    if short in SOLO_PAGES:
        return [world.solo]
    if short in TEAM_PAGES or STAGE_TAB in variant:
        return [world.team]
    return [world.solo, world.team]


def _values(page_world: PageWorld, tournament, endpoint: str) -> dict:
    world = page_world.world
    kind = 'sponsor' if 'sponsor' in endpoint else 'tournament'
    values = {
        **page_world.objects,
        'party_id': world.party.id,
        'logo_asset_id': page_world.objects[f'{kind}_logo_asset_id'],
        'filename': STATIC_FILES.get(endpoint, ''),
    }
    if tournament is None:
        return values
    solo = tournament.id == world.solo.id
    match = world.matches.get('solo' if solo else 'team')
    stage_ids = page_world.stages[tournament.id]
    values.update(
        tournament_id=tournament.id,
        slug=tournament.slug,
        stage_id=stage_ids[0] if stage_ids else None,
        prize_id=page_world.prizes[tournament.id],
        participant_id=world.participant_ids['S' if solo else 'A'],
        match_id=match.id if match is not None else None,
    )
    return values


def _call(env, app: str, rule: str, values: dict) -> Call:
    url = build_url(app, rule, values)
    if app != 'api':
        return Call(method='GET', url=url)
    return Call(
        method='GET',
        url=f'{url}?party_id={values["party_id"]}',
        headers={'Authorization': f'Bearer {env.api_token}'},
    )


def _user(env, app: str, short: str):
    if app == 'admin':
        return env.cast.admin
    if app == 'site' and short in SITE_USERS:
        return env.cast.roles[SITE_USERS[short]]
    return None
