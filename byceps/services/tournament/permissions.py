"""
byceps.services.tournament.permissions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import lazy_gettext

from byceps.util.authz import register_permissions


register_permissions(
    'tournament',
    [
        ('view', lazy_gettext('View tournaments')),
        (
            'participate',
            lazy_gettext('Participate in tournaments'),
        ),
        ('report_result', lazy_gettext('Report match results')),
        ('manage', lazy_gettext('Manage tournaments')),
        ('admin', lazy_gettext('Administer tournaments')),
    ],
)
