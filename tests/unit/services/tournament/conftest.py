"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import force_locale
import pytest

from byceps.services.tournament.extensions import load_extensions


@pytest.fixture(scope='session', autouse=True)
def tournament_extensions_loaded():
    """Load the extensions before a test swaps a hook list, so that they
    register with the real lists and not with a test's stand-in."""
    load_extensions()


@pytest.fixture(autouse=True)
def english_texts(app):
    """Run each test in its own app context with English texts.

    Services translate their messages with `gettext`; without a fixed
    locale, the result would depend on the order of the tests.
    """
    with app.app_context(), force_locale('en'):
        yield
