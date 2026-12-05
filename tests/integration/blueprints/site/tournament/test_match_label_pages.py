"""
The pages show match labels in the language of the visitor, name the
origin of a loser's slot, show the podium of a closed tournament and
mark the participants tab.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament import (
    match_queries,
    tournament_lifecycle_service,
    tournament_prize_service,
)
from byceps.services.tournament.models import (
    MatchState,
    RuleTemplateBodyFormat,
    StageType,
)

from tests.helpers import generate_token, http_client
from tests.integration.services.tournament.service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
    _report_as_admin,
)


SITE = 'http://www.acmecon.test/tournaments'


def _live(
    party,
    admin_user,
    make_user,
    make_ticket_category,
    stage_type,
    count,
    settings=None,
):
    tournament = _create_solo_duel(
        party.id, admin_user, 'labels-' + generate_token().lower(), 'Cup'
    )
    stage = _create_stage(
        party.id, tournament.id, admin_user, stage_type, 'Main', settings
    )
    users = _make_users(make_user, 'Lbl', count)
    _register_with_tickets(party.id, tournament.id, users, make_ticket_category)
    _publish(party.id, tournament.id, admin_user)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)
    return tournament


def _play_ready(party, tournament, admin_user) -> int:
    played = 0
    for match in match_queries.get_matches_for_tournament(
        party.id, tournament.id
    ):
        if match.state != MatchState.ready:
            continue
        _report_as_admin(
            party.id,
            tournament.id,
            match.id,
            admin_user,
            idempotency_key=generate_token(),
            winner_slot=1,
            score={'display': '2:1', 'slots': {'1': 2, '2': 1}},
        ).unwrap()
        played += 1
    return played


def _get(site_app, path, language):
    with http_client(site_app) as client:
        return client.get(
            f'{SITE}/{path}', headers={'Accept-Language': language}
        )


def test_double_elimination_labels_follow_the_language(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _live(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        StageType.double_elimination,
        8,
    )
    _play_ready(party, tournament, admin_user)

    english = _get(site_app, f'{tournament.slug}/bracket', 'en').text
    german = _get(site_app, f'{tournament.slug}/bracket', 'de').text

    assert 'WB Semi #1' in english
    assert 'Loser of WB Semi #1' in english
    assert 'Gewinnerbaum, Halbfinale 1' in german
    assert 'Verlierer Gewinnerbaum, Halbfinale 1' in german
    assert 'Großes Finale' in german
    # The internal label stays in the markup for scripts, and only there.
    assert 'data-match-label="WB Semi #1"' in german
    assert german.count('WB Semi #1') == german.count(
        'data-match-label="WB Semi #1"'
    )


def test_third_place_match_is_named_and_draws_no_lines(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _live(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        StageType.single_elimination,
        4,
        {'include_consolation_final': True},
    )

    german = _get(site_app, f'{tournament.slug}/bracket', 'de').text

    assert 'Spiel um Platz 3' in german
    assert 'Halbfinale 1' in german
    assert 'Verlierer Halbfinale 1' in german
    assert 'is-consolation-final' in german
    assert 'data-no-connectors="true"' in german


def test_closed_tournament_shows_the_podium_with_prizes(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _live(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        StageType.single_elimination,
        4,
    )
    tournament_prize_service.create_tournament_prize(
        tournament.id, 1, RuleTemplateBodyFormat.markdown, 'Golden mouse'
    ).unwrap()
    before = _get(site_app, tournament.slug, 'en').text
    played = _play_ready(party, tournament, admin_user)
    while played:
        played = _play_ready(party, tournament, admin_user)
    tournament_lifecycle_service.close_tournament(
        party.id, tournament.id, admin_user
    ).unwrap()

    after = _get(site_app, tournament.slug, 'en').text

    assert (
        '<h2 class="tournament-overview-prizes-title">Result</h2>' not in before
    )
    assert '<h2 class="tournament-overview-prizes-title">Result</h2>' in after
    assert 'Golden mouse' in after


def test_participants_page_marks_its_own_tab(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _live(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        StageType.single_elimination,
        4,
    )

    html = _get(site_app, f'{tournament.slug}/participants', 'en').text

    assert 'aria-current="page"' in html
    current = html.split('aria-current="page"')[1].split('</a>')[0]
    assert 'Participants' in current
