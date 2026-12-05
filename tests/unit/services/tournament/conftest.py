"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import force_locale
import pytest


@pytest.fixture(autouse=True)
def english_texts(app):
    """Run each test in its own app context with English texts.

    Services translate their messages with `gettext`; without a fixed
    locale, the result would depend on the order of the tests.
    """
    with app.app_context(), force_locale('en'):
        yield
