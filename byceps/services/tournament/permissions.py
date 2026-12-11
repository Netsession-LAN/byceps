"""
byceps.services.tournament.permissions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import lazy_gettext

from byceps.util.authz import register_permissions


register_permissions(
    'tournament',
    [
        ('view', lazy_gettext('View tournaments')),
        ('manage', lazy_gettext('Manage tournaments')),
        ('admin', lazy_gettext('Administer tournaments')),
    ],
)
