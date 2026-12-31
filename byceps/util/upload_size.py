"""
byceps.util.upload_size
~~~~~~~~~~~~~~~~~~~~~~~

Tell users about the maximum size of uploads.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from urllib.parse import urlsplit

from flask import current_app, request
from flask_babel import format_decimal, gettext


def get_max_upload_size() -> int | None:
    """Return the maximum size of a request body, in bytes."""
    return current_app.config.get('MAX_CONTENT_LENGTH')


def format_size(size_in_bytes: int) -> str:
    """Format the size in megabytes, as used for upload limits."""
    megabytes = size_in_bytes / (1024 * 1024)
    return f'{format_decimal(megabytes, format="#,##0.#")} MB'


def get_upload_too_large_message() -> str:
    """Return a message saying that the upload is too large."""
    max_size = get_max_upload_size()
    if not max_size:
        return gettext('The uploaded data is too large.')

    return gettext(
        'The uploaded data is too large. At most %(max_size)s are allowed.',
        max_size=format_size(max_size),
    )


def get_same_host_referrer_path() -> str | None:
    """Return path and query of the referring page if it is on the
    current host.

    Other hosts are ignored to avoid an open redirect.
    """
    referrer = request.referrer
    if not referrer:
        return None

    parts = urlsplit(referrer)
    if parts.netloc != request.host:
        return None

    path = parts.path or '/'
    return f'{path}?{parts.query}' if parts.query else path
