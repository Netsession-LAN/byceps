"""
The API keeps the round labels as they were (screens read them) and adds
the kind of each match next to them.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament.models import StageType, TournamentMode


BASE = 'http://api.ns.test/v1/tournaments/tournaments'


def _matches(client, headers, party, tournament):
    data = client.get(
        f'{BASE}/{tournament.id}?party_id={party.id}',
        headers=headers | {'Accept-Language': 'de-DE'},
    ).get_json()
    return data['matches']


def test_double_elimination_labels_stay_english_with_kinds(
    api_client, read_headers, make_live_tourney
):
    party, tournament = make_live_tourney(
        TournamentMode.duel, StageType.double_elimination, 8
    )
    matches = _matches(api_client, read_headers, party, tournament)
    kind_by_label = {m['round_label']: m['round_kind'] for m in matches}

    assert kind_by_label['WB Semi #1'] == 'winner_semi_final'
    assert kind_by_label['WB Final'] == 'winner_final'
    assert kind_by_label['LB Final'] == 'loser_final'
    assert kind_by_label['Grand Final'] == 'grand_final'
    assert kind_by_label['WB #1'] == 'winner_round'


def test_single_elimination_kinds(api_client, read_headers, make_live_tourney):
    party, tournament = make_live_tourney(
        TournamentMode.duel, StageType.single_elimination, 4
    )
    matches = _matches(api_client, read_headers, party, tournament)
    kind_by_label = {m['round_label']: m['round_kind'] for m in matches}

    assert kind_by_label['Final'] == 'final'
    assert kind_by_label['Semi #1'] == 'semi_final'
