"""
Where each form of the inventory is submitted (completeness proof N10):
the route that validates it, the world it needs, the user who sends
it, and a valid submission to start from. The cases themselves come
from the field definitions (`form_cases.py`); this table only says
where to send them. Whether the route really validates the form is
checked on every request (`test_form_rules.py`), and a form without a
route fails `test_every_form_has_a_route`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from io import BytesIO
from typing import Any

from flask_babel import to_utc
from PIL import Image

from byceps.services.tournament import (
    stage_service,
    tournament_category_service,
)
from byceps.services.tournament.domain_service import (
    ADMIN_SETTABLE_PARTICIPANT_STATUSES,
)
from byceps.services.tournament.models import RegistrationMode, StageType

from tests.helpers import generate_token

from .form_cases import START
from .permission_world import DRAFT, PLAYING, create_tournament
from .state_world import write_fields


ADMIN_LIVE, ADMIN_DRAFT = 'admin-live', 'admin-draft'
SITE_DRAFT, SITE_PLAYING = 'site-draft', 'site-playing'
ADMIN = 'admin'
SITE_PHASES = {SITE_DRAFT: DRAFT, SITE_PLAYING: PLAYING}


@dataclass
class FormWorld:
    ids: dict[str, Any]
    tournament_ids: set
    party_ids: set
    users: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, kw_only=True)
class Binding:
    app: str
    endpoint: str
    context: str
    user: str  # `admin`, a site role or a player of the cast
    baseline: Callable[[FormWorld], dict]
    values: Callable[[FormWorld], dict] = lambda world: world.ids
    before: tuple[str, ...] = ()  # forms whose baseline is sent first
    # brings the stored state back before each case (sections compare
    # with stored values)
    prepare: Callable[[Any, FormWorld], None] | None = None


def png_upload() -> tuple[BytesIO, str]:
    buffer = BytesIO()
    Image.new('RGB', (8, 8)).save(buffer, 'PNG')
    buffer.seek(0)
    return buffer, 'logo.png'


def _unique(prefix: str) -> str:
    return prefix + generate_token(8).lower()


def _newcomer(world: FormWorld) -> str:
    return world.users['newcomer'].screen_name


def _section(
    name: str, tournament: str = 'tournament_id'
) -> Callable[[FormWorld], dict]:
    """The address of a settings section; the team-only fields (coins:
    who pays, advanced: substitutes, roster lock) need a team
    tournament."""
    return lambda world: {
        **world.ids,
        'tournament_id': world.ids[tournament],
        'section_name': name,
    }


def _stored_times(env, world: FormWorld) -> None:
    """START (local time, as the forms read it) as the stored start,
    registration deadline and roster lock; no check-in."""
    with env.apps['admin'].test_request_context():
        stored = to_utc(datetime.fromisoformat(START))
    for key in ('tournament_id', 'team_tournament_id'):
        write_fields(
            _Ref(world.ids[key]),
            starts_at=stored,
            registration_deadline=stored,
            roster_lock_at=stored,
            checkin_open_at=None,
            checkin_close_at=None,
        )


@dataclass(frozen=True)
class _Ref:
    id: Any


BINDINGS: dict[str, Binding] = {
    'CoinAdjustmentForm': Binding(
        app='admin', endpoint='coins_adjust', context=ADMIN_LIVE, user=ADMIN,
        baseline=lambda w: {
            'screen_name': _newcomer(w), 'plus_amount': '1',
            'minus_amount': '0', 'note': 'Bonus',
        },
    ),
    'CoinSettingsForm': Binding(
        app='admin', endpoint='coins_update', context=ADMIN_LIVE, user=ADMIN,
        baseline=lambda w: {
            'enabled': 'y', 'default_coin_amount': '0',
            'coin_name_singular': 'Coin', 'coin_name_plural': 'Coins',
        },
    ),
    'ManagedLogoLabelForm': Binding(
        app='admin', endpoint='tournament_logo_update', context=ADMIN_LIVE,
        user=ADMIN, baseline=lambda w: {'label': 'Logo'},
        values=lambda w: {'logo_asset_id': w.ids['tournament_logo_asset_id']},
    ),
    'ManagedLogoUploadForm': Binding(
        app='admin', endpoint='tournament_logo_upload', context=ADMIN_LIVE,
        user=ADMIN, baseline=lambda w: {'file': png_upload(), 'label': 'L'},
    ),
    'SponsorLogoForm': Binding(
        app='admin', endpoint='sponsor_logo_update', context=ADMIN_LIVE,
        user=ADMIN,
        baseline=lambda w: {'label': 'S', 'target_url': 'https://a.test/'},
        values=lambda w: {'logo_asset_id': w.ids['sponsor_logo_asset_id']},
    ),
    'SponsorLogoUploadForm': Binding(
        app='admin', endpoint='sponsor_logo_upload', context=ADMIN_LIVE,
        user=ADMIN,
        baseline=lambda w: {
            'file': png_upload(), 'label': 'S', 'target_url': 'https://a.test/',
        },
    ),
    'MatchChatMessageForm': Binding(
        app='site', endpoint='post_match_chat', context=SITE_PLAYING,
        user='solo_participant', baseline=lambda w: {'body': 'Good luck'},
    ),
    'MatchDisputeForm': Binding(
        app='admin', endpoint='match_dispute', context=ADMIN_LIVE, user=ADMIN,
        baseline=lambda w: {'reason_code': 'score_conflict', 'comment': 'C'},
    ),
    'MatchResultForm': Binding(
        app='admin', endpoint='match_set_result', context=ADMIN_LIVE,
        user=ADMIN,
        baseline=lambda w: {'slot_1_points': '2', 'slot_2_points': '1'},
    ),
    'MatchScheduleForm': Binding(
        app='admin', endpoint='match_reschedule', context=ADMIN_LIVE,
        user=ADMIN, baseline=lambda w: {'scheduled_at': START, 'comment': 'M'},
    ),
    'MatchScoreReportForm': Binding(
        app='site', endpoint='report_match_result', context=SITE_PLAYING,
        user='solo_participant',
        baseline=lambda w: {'slot_1_points': '1', 'slot_2_points': '0'},
    ),
    'MatchWalkoverForm': Binding(
        app='admin', endpoint='match_set_walkover', context=ADMIN_LIVE,
        user=ADMIN, baseline=lambda w: {'winner_slot': '1', 'comment': 'W'},
    ),
    'AdminParticipantAddForm': Binding(
        app='admin', endpoint='participant_add', context=ADMIN_DRAFT,
        user=ADMIN, baseline=lambda w: {'screen_name': _newcomer(w)},
    ),
    'ParticipantDisqualifyForm': Binding(
        app='admin', endpoint='participant_disqualify', context=ADMIN_LIVE,
        user=ADMIN, baseline=lambda w: {'reason_code': 'no_show', 'comment': 'D'},
    ),
    'ParticipantSeedForm': Binding(
        app='admin', endpoint='participant_set_seed', context=ADMIN_LIVE,
        user=ADMIN, baseline=lambda w: {'seed': '1'},
    ),
    'ParticipantStatusForm': Binding(
        app='admin', endpoint='participant_set_status', context=ADMIN_LIVE,
        user=ADMIN,
        baseline=lambda w: {
            'status': ADMIN_SETTABLE_PARTICIPANT_STATUSES[0].value
        },
    ),
    'StageForm': Binding(
        app='admin', endpoint='stage_create', context=ADMIN_DRAFT, user=ADMIN,
        baseline=lambda w: {
            'type': StageType.single_elimination.value, 'name': 'Stage',
        },
    ),
    'AdminTeamCreateForm': Binding(
        app='admin', endpoint='team_create', context=ADMIN_LIVE, user=ADMIN,
        baseline=lambda w: {
            'name': _unique('Team '), 'captain_screen_name': _newcomer(w),
        },
    ),
    'AdminTeamMemberAddForm': Binding(
        app='admin', endpoint='team_member_add', context=ADMIN_LIVE,
        user=ADMIN, baseline=lambda w: {'screen_name': _newcomer(w)},
    ),
    'TeamCreationForm': Binding(
        app='site', endpoint='create_team', context=SITE_DRAFT,
        user='ticket_not_in_tournament',
        baseline=lambda w: {'name': _unique('Team ')},
        values=lambda w: {'slug': w.ids['team_slug']},
    ),
    'TeamJoinForm': Binding(
        app='site', endpoint='join_team', context=SITE_DRAFT, user='newcomer',
        baseline=lambda w: {'invite_code': w.ids['invite_code']},
        values=lambda w: {'slug': w.ids['team_slug']},
    ),
    'TeamMemberAddForm': Binding(
        app='site', endpoint='add_team_member', context=SITE_DRAFT,
        user='captain', baseline=lambda w: {'screen_name': _newcomer(w)},
        values=lambda w: {
            'slug': w.ids['team_slug'], 'participant_id': w.ids['team_id'],
        },
    ),
    'TournamentCategoryForm': Binding(
        app='admin', endpoint='category_create', context=ADMIN_LIVE,
        user=ADMIN, baseline=lambda w: {'title': _unique('Cat ')},
    ),
    'TournamentPrizeForm': Binding(
        app='admin', endpoint='tournament_prize_create', context=ADMIN_LIVE,
        user=ADMIN,
        baseline=lambda w: {
            'position': '2', 'body_format': 'markdown', 'body': 'A cup',
        },
    ),
    'TournamentRuleTemplateForm': Binding(
        app='admin', endpoint='rule_template_create', context=ADMIN_LIVE,
        user=ADMIN,
        baseline=lambda w: {
            'slug': _unique('rules-'), 'title': 'Rules',
            'body_format': 'markdown', 'body': 'Play fair.',
        },
    ),
    'TournamentCreateForm': Binding(
        app='admin', endpoint='create', context=ADMIN_DRAFT, user=ADMIN,
        baseline=lambda w: {
            'title': 'Created', 'game': 'Game',
            'category_id': str(w.ids['category_id']), 'starts_at': START,
            'registration_mode': 'solo', 'team_size': '2',
            'participant_limit': '8',
            'structure_template': 'single_elimination',
            'slug': _unique('create-'),
        },
    ),
    'GeneralSettingsForm': Binding(
        app='admin', endpoint='settings_update', context=ADMIN_DRAFT,
        user=ADMIN, values=_section('general'), prepare=_stored_times,
        baseline=lambda w: {
            'title': 'Updated', 'game': 'Game',
            'category_id': str(w.ids['category_id']), 'starts_at': START,
        },
    ),
    'RegistrationSettingsForm': Binding(
        app='admin', endpoint='settings_update', context=ADMIN_DRAFT,
        user=ADMIN, values=_section('registration'), prepare=_stored_times,
        baseline=lambda w: {
            'registration_mode': 'solo', 'team_size': '2',
            'participant_limit': '', 'registration_deadline': '',
        },
    ),
    'CheckinSettingsForm': Binding(
        app='admin', endpoint='settings_update', context=ADMIN_DRAFT,
        user=ADMIN, values=_section('checkin'), prepare=_stored_times,
        baseline=lambda w: {'checkin_open_at': '', 'checkin_close_at': ''},
    ),
    'CoinsSettingsForm': Binding(
        app='admin', endpoint='settings_update', context=ADMIN_DRAFT,
        user=ADMIN, values=_section('coins', 'team_tournament_id'),
        before=('CoinSettingsForm',), prepare=_stored_times,
        baseline=lambda w: {
            'coin_cost': '0', 'coin_refund_policy': 'until_first_match',
            'coin_charge_mode': 'all_members',
        },
    ),
    'AdvancedSettingsForm': Binding(
        app='admin', endpoint='settings_update', context=ADMIN_DRAFT,
        user=ADMIN, values=_section('advanced', 'team_tournament_id'),
        prepare=_stored_times,
        baseline=lambda w: {
            'substitute_count': '0', 'roster_lock_at': '',
            'visible_on_site': 'y', 'registration_open': 'y',
        },
    ),
}  # fmt: skip


# --- worlds -----------------------------------------------------------------


def build_world(env, context: str) -> FormWorld:
    users = {**env.cast.roles, **env.cast.players, ADMIN: env.cast.admin}
    if context == ADMIN_LIVE:
        world = env.admin_world(shared=False)
        return FormWorld(
            ids=dict(world.ids),
            tournament_ids=set(world.tournament_ids),
            party_ids=set(world.party_ids),
            users=users,
        )
    if context == ADMIN_DRAFT:
        return _admin_draft_world(env, users)
    world = env.site_world(SITE_PHASES[context], shared=False)
    match = world.matches.get('solo')
    return FormWorld(
        ids={
            'slug': world.solo.slug,
            'team_slug': world.team.slug,
            'team_id': world.participant_ids['A'],
            'match_id': match.id if match is not None else None,
            'invite_code': world.invite_code,
        },
        tournament_ids=set(world.tournament_ids),
        party_ids=set(world.party_ids),
        users=users,
    )


def _admin_draft_world(env, users: dict) -> FormWorld:
    party, admin = env.parties[0], env.cast.admin
    tournament = create_tournament(party, admin, RegistrationMode.solo)
    team_tournament = create_tournament(party, admin, RegistrationMode.team)
    stage = stage_service.create_stage(
        party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination, name='Stage', settings={}
        ),
        admin,
    ).unwrap()
    category = tournament_category_service.create_tournament_category(
        party.id, _unique('Draft ')
    ).unwrap()
    return FormWorld(
        ids={
            'party_id': party.id,
            'tournament_id': tournament.id,
            'team_tournament_id': team_tournament.id,
            'stage_id': stage.id,
            'category_id': category.id,
        },
        tournament_ids={tournament.id, team_tournament.id},
        party_ids={party.id},
        users=users,
    )
