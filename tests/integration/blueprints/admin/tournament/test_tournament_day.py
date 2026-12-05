"""
Admin: the tournament day – the work list on the overview, ending the
check-in early, the danger zone, refusals as text instead of disabled
buttons, and deciding matches right in the matches tab.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament import stage_service, tournament_queries
from byceps.services.tournament.blueprints import extension_points
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentMatch,
)
from byceps.services.tournament.models import MatchState, StageType

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    seeding_url,
    get_matches,
    page_text,
    pop_flashes,
    publish,
    tournament_path,
)


# shared fixtures
_no_stale_flashes = stage_fixtures._no_stale_flashes
add_players = stage_fixtures.add_players
make_tournament = stage_fixtures.make_tournament
manager = stage_fixtures.manager
manager_client = stage_fixtures.manager_client
ticket_category = stage_fixtures.ticket_category
tourney_app = stage_fixtures.tourney_app
viewer_client = stage_fixtures.viewer_client


ENDED = 'Der Check-in wurde beendet.'
NOT_OPEN = 'Der Check-in ist gerade nicht geöffnet.'
DRAFT_ONLY_OPEN = (
    'Im Entwurf lässt sich nur einchecken, solange der Check-in geöffnet ist.'
)
ONLY_IN_DRAFT = 'Teilnehmer lassen sich nur im Entwurf verwalten.'


def _with_window(make_tournament, *, opens_in_hours: int):
    now = datetime.utcnow()
    return make_tournament(
        checkin_open_at=now + timedelta(hours=opens_in_hours),
        checkin_close_at=now + timedelta(hours=opens_in_hours + 2),
    )


def _create_stage(tournament, manager):
    return stage_service.create_stage(
        tournament.party_id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination,
            name='KO',
            settings={'include_consolation_final': False},
        ),
        manager,
    ).unwrap()


def _close_at(tournament) -> datetime:
    db.session.expire_all()
    return db.session.get(DbTournament, tournament.id).checkin_close_at


# overview: work list and danger zone


def test_the_overview_lists_the_work_of_the_day(
    manager_client, make_tournament, add_players, manager
):
    tournament = _with_window(make_tournament, opens_in_hours=-1)
    _create_stage(tournament, manager)
    add_players(tournament, 2)

    text = page_text(manager_client.get(tournament_path(tournament)))

    assert 'Arbeitsliste' in text
    assert '0 von 2 Teilnehmern eingecheckt.' in text
    assert 'Check-in jetzt beenden' in text
    # the stage cannot be drawn while the check-in is open: said as text
    assert 'Noch nicht ausgelost.' in text
    assert 'Der Check-in läuft noch' in text
    assert 'Gefahrenzone' in text


def test_an_extension_adds_a_row_to_the_work_list(
    manager_client, make_tournament, monkeypatch
):
    tournament = make_tournament()

    def provide(party_id, tournament, context):
        return [
            extension_points.WorklistRow(
                title='Tickets',
                text='2 tickets without a user.',
                action_label='Match now',
                action_endpoint='.view',
                action_args={
                    'party_id': tournament.party_id,
                    'tournament_id': tournament.id,
                    'tab': 'nowhere',
                },
                refusal='The registration is still open.',
            )
        ]

    monkeypatch.setattr(extension_points, '_worklist_row_providers', [])
    extension_points.add_worklist_row_provider(provide)

    text = page_text(manager_client.get(tournament_path(tournament)))

    assert '2 tickets without a user.' in text
    # an action that is not possible names its reason instead
    assert 'The registration is still open.' in text
    assert 'tab=nowhere' not in text


def test_the_danger_zone_holds_cancel_and_delete(
    manager_client, make_tournament
):
    tournament = make_tournament()

    text = page_text(manager_client.get(tournament_path(tournament)))

    start = text.index('Gefahrenzone')
    assert 'Turnier absagen' in text[start:]
    assert '/delete' in text[start:]
    assert '/delete' not in text[:start]


def test_a_viewer_sees_neither_work_actions_nor_danger_zone(
    viewer_client, make_tournament
):
    tournament = _with_window(make_tournament, opens_in_hours=-1)

    text = page_text(viewer_client.get(tournament_path(tournament)))

    assert 'Check-in jetzt beenden' not in text
    assert 'Gefahrenzone' not in text


# ending the check-in


def test_ending_the_checkin_closes_the_window_once(
    manager_client, make_tournament
):
    tournament = _with_window(make_tournament, opens_in_hours=-1)
    url = f'{tournament_path(tournament)}/checkin/end'

    response = manager_client.post(url, data={'return_to': 'participants'})

    assert response.status_code == 302
    assert response.location.endswith('?tab=participants')
    assert pop_flashes(manager_client) == [ENDED]
    assert _close_at(tournament) <= datetime.utcnow()

    manager_client.post(url)

    assert pop_flashes(manager_client) == [NOT_OPEN]


def test_a_viewer_cannot_end_the_checkin(viewer_client, make_tournament):
    tournament = _with_window(make_tournament, opens_in_hours=-1)
    close_at = _close_at(tournament)

    response = viewer_client.post(f'{tournament_path(tournament)}/checkin/end')

    assert response.status_code == 403
    assert _close_at(tournament) == close_at


# drawing a stage while the check-in runs


def test_the_draw_page_names_the_reason_and_ends_the_checkin(
    manager_client, make_tournament, add_players, manager
):
    tournament = _with_window(make_tournament, opens_in_hours=-1)
    stage = _create_stage(tournament, manager)
    add_players(tournament, 2)
    url = f'{tournament_path(tournament)}/stages/{stage.id}/generate'

    response = manager_client.get(seeding_url(url))

    assert response.status_code == 200
    text = page_text(response)
    assert 'Jetzt nicht auslosbar' in text
    assert 'Der Check-in läuft noch' in text
    assert f'name="stage_id" value="{stage.id}"' in text

    response = manager_client.post(
        f'{tournament_path(tournament)}/checkin/end',
        data={'stage_id': str(stage.id)},
    )

    assert response.location.endswith(f'?tab=seeding&stage_id={stage.id}')
    assert pop_flashes(manager_client) == [ENDED]
    # Nobody checked in: the page now names the next reason.
    text = page_text(manager_client.get(seeding_url(url)))
    assert 'Der Check-in läuft noch' not in text
    assert 'mindestens 2 Teilnehmer' in text


def test_the_draw_page_names_too_few_participants(
    manager_client, make_tournament, add_players, manager
):
    """The reason for the participants is shown on the page as well,
    not as a redirect."""
    tournament = make_tournament()
    stage = _create_stage(tournament, manager)
    add_players(tournament, 1)
    url = f'{tournament_path(tournament)}/stages/{stage.id}/generate'

    response = manager_client.get(seeding_url(url))

    assert response.status_code == 200
    text = page_text(response)
    assert 'Jetzt nicht auslosbar' in text
    assert 'mindestens 2 Teilnehmer' in text


# participants tab


def test_participants_are_checked_in_while_the_window_is_open(
    manager_client, make_tournament, add_players
):
    tournament = _with_window(make_tournament, opens_in_hours=-1)
    add_players(tournament, 1)

    text = page_text(
        manager_client.get(f'{tournament_path(tournament)}?tab=participants')
    )

    assert 'Check-in: Offen' in text
    assert '>Einchecken</button>' in text
    assert DRAFT_ONLY_OPEN not in text


def test_before_the_window_a_draft_names_why_nobody_checks_in(
    manager_client, make_tournament, add_players
):
    tournament = _with_window(make_tournament, opens_in_hours=2)
    add_players(tournament, 1)

    text = page_text(
        manager_client.get(f'{tournament_path(tournament)}?tab=participants')
    )

    assert 'Check-in: noch nicht geöffnet' in text
    assert DRAFT_ONLY_OPEN in text
    assert '>Einchecken</button>' not in text


def test_a_reason_for_every_participant_is_named_once(
    manager_client, make_tournament, add_players
):
    tournament = _with_window(make_tournament, opens_in_hours=2)
    add_players(tournament, 3)

    text = page_text(
        manager_client.get(f'{tournament_path(tournament)}?tab=participants')
    )

    assert text.count(DRAFT_ONLY_OPEN) == 1


def test_while_running_admins_check_in_before_the_window(
    manager_client, make_tournament, add_players, manager
):
    tournament = _with_window(make_tournament, opens_in_hours=2)
    _create_stage(tournament, manager)
    add_players(tournament, 2)
    publish(tournament, manager)

    text = page_text(
        manager_client.get(f'{tournament_path(tournament)}?tab=participants')
    )

    assert '>Einchecken</button>' in text


def test_the_addition_form_is_shown_only_when_possible(
    manager_client, make_tournament, add_players, manager
):
    tournament = make_tournament()
    _create_stage(tournament, manager)
    add_players(tournament, 2)
    url = f'{tournament_path(tournament)}?tab=participants'

    assert 'name="screen_name"' in page_text(manager_client.get(url))
    assert 'list="tournament-admin-screen-names"' in page_text(
        manager_client.get(url)
    )  # The display names of the party's ticket users

    publish(tournament, manager)
    text = page_text(manager_client.get(url))

    assert 'name="screen_name"' not in text
    assert ONLY_IN_DRAFT in text


# participant page


def test_a_player_has_a_seed_but_no_team_status(
    manager_client, make_tournament, add_players
):
    tournament = make_tournament()
    (participant,) = add_players(tournament, 1)
    url = f'{tournament_path(tournament)}/participants/{participant.id}'

    text = page_text(manager_client.get(url))

    assert f'/participants/{participant.id}/seed"' in text
    assert f'/participants/{participant.id}/status' not in text

    response = manager_client.post(
        f'{url}/seed', data={'seed': '1', 'return_to': 'participant'}
    )

    assert response.location.endswith(f'/participants/{participant.id}')
    assert pop_flashes(manager_client) == ['Setzplatz wurde gespeichert.']
    (stored,) = tournament_queries.get_participants_for_tournament(
        tournament.party_id, tournament.id
    )
    assert stored.seed == 1


# matches tab


def test_a_match_is_decided_in_its_row(
    manager_client, make_tournament, add_players, manager
):
    tournament = make_tournament()
    stage = _create_stage(tournament, manager)
    add_players(tournament, 2)
    publish(tournament, manager)
    stage_fixtures.generate(manager_client, tournament, stage)
    pop_flashes(manager_client)
    (match,) = get_matches(tournament, stage)

    text = page_text(
        manager_client.get(f'{tournament_path(tournament)}?tab=matches')
    )

    assert 'Spielbereit (1)' in text
    assert 'data-situation="ready"' in text
    result_url = f'{tournament_path(tournament)}/matches/{match.id}/result'
    assert f'/matches/{match.id}/result"' in text
    assert f'/matches/{match.id}/walkover"' in text

    response = manager_client.post(
        result_url, data={'slot_1_points': '2', 'slot_2_points': '1'}
    )

    assert response.location.endswith('?tab=matches')
    (match,) = get_matches(tournament, stage)
    assert match.state == MatchState.completed


def test_a_stage_group_counts_only_the_matches_it_lists(
    manager_client, make_tournament, add_players, manager
):
    tournament = make_tournament()
    stage = _create_stage(tournament, manager)
    add_players(tournament, 4)
    publish(tournament, manager)
    stage_fixtures.generate(manager_client, tournament, stage)
    pop_flashes(manager_client)
    matches = get_matches(tournament, stage)
    review = next(m for m in matches if m.state == MatchState.ready)
    db.session.execute(
        update(DbTournamentMatch)
        .where(DbTournamentMatch.id == review.id)
        .values(state=MatchState.needs_admin_review.value)
    )
    db.session.commit()

    text = page_text(
        manager_client.get(f'{tournament_path(tournament)}?tab=matches')
    )

    assert f'{len(matches) - 1} Matches' in text
    assert f'{len(matches)} Matches' not in text
