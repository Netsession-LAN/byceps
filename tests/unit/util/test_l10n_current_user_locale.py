"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import gettext

from byceps.util.l10n import get_current_user_locale


def test_no_locale_without_user_and_request(app):
    with app.app_context():
        assert get_current_user_locale() is None


def test_gettext_works_without_user_and_request(app):
    with app.app_context():
        # Falls back to a default locale instead of failing.
        assert gettext('Tournaments') in {'Tournaments', 'Turniere'}
