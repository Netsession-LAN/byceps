"""
byceps.services.tournament.unique_commit
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Commit a new or changed row whose value must be unique, e.g. a slug.

A service checks first whether the value is taken and refuses it with
a message. A second action at the same time passes the same check; the
unique constraint of the database then refuses the later commit. That
one is rolled back and refused with the same message, as it would be
if it had come later.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.exc import IntegrityError

from byceps.database import db
from byceps.util.result import Err, Ok, Result


def commit_unless_taken(
    is_taken: Callable[[], bool], taken_message: Callable[[], str]
) -> Result[None, str]:
    """Commit; if a unique constraint refuses it and the value has been
    taken in the meantime, roll back and return the message.

    The message is built only then: a commit that succeeds translates
    nothing.

    Any other violation is raised, as before.
    """
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        if not is_taken():
            raise
        return Err(taken_message())

    return Ok(None)
