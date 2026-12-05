"""
FFA and FlatOut 2 results store their score text language-neutral; it is
translated only when it is shown.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import force_locale
import pytest

from byceps.services.tournament.blueprints.admin.result_form_helpers import (
    build_flatout2_score_and_ranking,
)
from byceps.services.tournament.score_display import get_score_display


def test_a_flatout2_score_is_stored_without_translation():
    with force_locale('de'):
        score, _ = build_flatout2_score_and_ranking({1: 10, 2: 8})

    assert score['display'] == 'Recorded'


@pytest.mark.parametrize(
    ('locale', 'expected'),
    [
        ('de', 'Erfasst'),
        ('en', 'Recorded'),
    ],
)
def test_the_stored_marker_is_shown_in_the_language_of_the_viewer(
    locale, expected
):
    with force_locale(locale):
        assert get_score_display({'display': 'Recorded'}) == expected


@pytest.mark.parametrize(
    ('score', 'expected'),
    [
        ({'display': ' 2:1 '}, '2:1'),
        ({'display': ''}, None),
        ({'display': None}, None),
        ({}, None),
        (None, None),
    ],
)
def test_other_score_texts_are_shown_as_they_are(score, expected):
    assert get_score_display(score) == expected
