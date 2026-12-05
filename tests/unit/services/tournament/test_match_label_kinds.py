"""
The internal match labels stay as they are (the API hands them out);
logic asks for the kind, and pages show the translated label.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import force_locale
import pytest

from byceps.services.tournament.blueprints.site.match_label_kinds import (
    MatchKind,
    display_match_label,
    get_match_kind,
    parse_match_label,
)


@pytest.mark.parametrize(
    ('label', 'kind', 'number'),
    [
        ('Final', MatchKind.final, None),
        ('Final #2', MatchKind.final, 2),
        ('Semi #1', MatchKind.semi_final, 1),
        ('Semi-Final', MatchKind.semi_final, None),
        ('Consolation Final', MatchKind.third_place, None),
        ('Quali #3', MatchKind.qualification, 3),
        ('WB #4', MatchKind.winner_round, 4),
        ('WB Semi #2', MatchKind.winner_semi_final, 2),
        ('WB Final', MatchKind.winner_final, None),
        ('LB #1', MatchKind.loser_round, 1),
        ('LB Semi #1', MatchKind.loser_semi_final, 1),
        ('LB Final', MatchKind.loser_final, None),
        ('Grand Final', MatchKind.grand_final, None),
        ('Grand Final #2', MatchKind.grand_final, 2),
        ('Double Grand Final', MatchKind.grand_final_reset, None),
        ('M #7', MatchKind.match, 7),
        ('Match #1', MatchKind.match, 1),
        ('Round of the champions', MatchKind.match, None),
    ],
)
def test_parse_match_label(label, kind, number):
    parsed = parse_match_label(label)

    assert parsed.kind == kind
    assert parsed.number == number


def test_a_qualification_round_keeps_its_round_number():
    parsed = parse_match_label('Quali 2 #1')

    assert parsed.kind == MatchKind.qualification
    assert parsed.round_no == 2
    assert parsed.number == 1


@pytest.mark.parametrize('label', [None, ''])
def test_no_label_is_a_plain_match(label):
    assert get_match_kind(label) == MatchKind.match
    assert display_match_label(label) == ''


@pytest.mark.parametrize(
    'label',
    [
        'Final',
        'Semi #1',
        'Quali #2',
        'Quali 2',
        'Quali 2 #1',
        'WB #3',
        'WB Semi #1',
        'WB Final',
        'LB #2',
        'LB Semi #1',
        'LB Final',
        'Grand Final',
        'Double Grand Final',
        'M #5',
        'Match #1',
    ],
)
def test_english_labels_stay_as_they_are(label):
    assert display_match_label(label) == label


def test_the_third_place_match_is_named_as_such():
    assert display_match_label('Consolation Final') == 'Third place match'


@pytest.mark.parametrize(
    ('label', 'expected'),
    [
        ('Final', 'Finale'),
        ('Semi #1', 'Halbfinale 1'),
        ('Consolation Final', 'Spiel um Platz 3'),
        ('WB Semi #2', 'Gewinnerbaum, Halbfinale 2'),
        ('WB Final', 'Gewinnerbaum, Finale'),
        ('LB #1', 'Verliererbaum #1'),
        ('LB Final', 'Verliererbaum, Finale'),
        ('Grand Final', 'Großes Finale'),
        ('Double Grand Final', 'Großes Finale, Rückspiel'),
        ('Quali', 'Qualifikation'),
        ('M #5', 'M #5'),
    ],
)
def test_german_labels(label, expected):
    with force_locale('de'):
        assert display_match_label(label) == expected
