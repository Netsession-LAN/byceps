"""
Sanitized rule and prize texts, allowed logo types, normalized sponsor
links.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.blueprints.site.body_rendering import (
    render_formatted_body_html,
)
from byceps.services.tournament.logo_service import (
    ALLOWED_IMAGE_TYPES,
)
from byceps.services.tournament.models import RuleTemplateBodyFormat
from byceps.services.tournament.sponsor_link import normalize_target_url
from byceps.util.image.image_type import ImageType


@pytest.mark.parametrize('body_format', list(RuleTemplateBodyFormat))
@pytest.mark.parametrize(
    'payload',
    [
        '<script>alert(1)</script>',
        '<img src="x" onerror="alert(1)">',
        '<a href="javascript:alert(1)">x</a>',
    ],
)
def test_rule_and_prize_texts_are_sanitized(body_format, payload):
    html = str(render_formatted_body_html(f'Hallo {payload}', body_format))

    assert '<script' not in html
    assert 'onerror' not in html
    assert 'javascript:' not in html


def test_rule_texts_keep_harmless_markup():
    html = str(
        render_formatted_body_html(
            '# Regeln\n\n- **fair** spielen', RuleTemplateBodyFormat.markdown
        )
    )

    assert '<h1>Regeln</h1>' in html
    assert '<strong>fair</strong>' in html


def test_svg_uploads_are_not_allowed():
    assert ImageType.svg not in ALLOWED_IMAGE_TYPES


@pytest.mark.parametrize(
    ('value', 'expected'),
    [
        ('javascript:alert(1)', None),
        ('JavaScript:alert(1)', None),
        ('data:text/html,x', None),
        ('example.org', 'https://example.org'),
        ('https://www.noctua.at', 'https://www.noctua.at'),
        ('  ', None),
        (None, None),
    ],
)
def test_sponsor_target_url_is_normalized(value, expected):
    assert normalize_target_url(value) == expected
