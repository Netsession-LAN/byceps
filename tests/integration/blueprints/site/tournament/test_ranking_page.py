"""
The ranking page: a tournament that is over has a final ranking;
participants that were never drawn get no place.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament import match_queries
from byceps.services.tournament.blueprints.site.tournament_ranking import (
    compute_tournament_ranking,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import (
    MatchState,
    StageType,
    TournamentStatus,
)

from tests.helpers import http_client
from tests.integration.services.tournament.service_test_helpers import (
    _admin_report,
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
)


def _make_started_duel(party, admin_user, make_user, make_ticket_category):
    """A single elimination with four drawn players, one match decided,
    and a fifth player who was never drawn."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'ranking-page-', 'Ranking Page Cup'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main',
    )
    users = _make_users(make_user, 'RankPage', 5)
    _register_with_tickets(party.id, tournament.id, users, make_ticket_category)
    late_participant = db.session.scalars(
        db.select(DbTournamentParticipant).filter_by(
            tournament_id=tournament.id, user_id=users[-1].id
        )
    ).one()
    # Kept out of the draw, like a participant that missed the check-in.
    parking = _create_solo_duel(
        party.id, admin_user, 'ranking-parking-', 'Parking Cup'
    )
    late_participant.tournament_id = parking.id
    db.session.flush()
    _publish(party.id, tournament.id, admin_user)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)
    late_participant.tournament_id = tournament.id
    db.session.commit()

    matches = match_queries.get_matches_for_tournament(party.id, tournament.id)
    first = next(m for m in matches if m.state == MatchState.ready)
    _admin_report(party.id, tournament.id, first, admin_user, 1, 'rp')
    return tournament, users[-1]


def _close(tournament_id) -> None:
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament_id)
        .values(status=TournamentStatus.closed)
    )
    db.session.commit()


def test_a_tournament_that_is_over_has_a_final_ranking(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament, _ = _make_started_duel(
        party, admin_user, make_user, make_ticket_category
    )

    running = compute_tournament_ranking(party.id, tournament.id)
    over = compute_tournament_ranking(
        party.id, tournament.id, is_tournament_over=True
    )
    _close(tournament.id)
    with http_client(site_app) as client:
        page = client.get(
            f'http://www.acmecon.test/tournaments/{tournament.slug}/ranking',
            headers={'Accept-Language': 'en'},
        ).text

    assert running.has_data
    assert not running.is_final
    assert over.is_final
    assert 'Final ranking' in page
    assert 'The tournament is over.' in page


def test_participants_never_drawn_get_no_place(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament, late_user = _make_started_duel(
        party, admin_user, make_user, make_ticket_category
    )

    ranking = compute_tournament_ranking(party.id, tournament.id)
    with http_client(site_app) as client:
        page = client.get(
            f'http://www.acmecon.test/tournaments/{tournament.slug}/ranking',
            headers={'Accept-Language': 'en'},
        ).text

    ranked_ids = {row['participant'].user_id for row in ranking.rows}
    assert late_user.id not in ranked_ids
    assert len(ranking.rows) == 4
    assert [p.user_id for p in ranking.not_entered] == [late_user.id]
    assert 'Did not compete' in page
