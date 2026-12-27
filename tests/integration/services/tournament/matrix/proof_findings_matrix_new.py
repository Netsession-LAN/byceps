"""
The new findings of the pair matrix, and the rule
helpers of `proof_findings_matrix.py`.

Most of them have one cause: a service reads a row, checks it and
writes, without a lock – the tournament (its status, its stages, its
open matches), a team, a stage, a logo, a prize – so a second action
at the same time passes the same check (both accepted, logged twice)
or writes into what the first one deletes (server error).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .proof_known import KnownProofFinding, case_in


SERVICE = 'byceps/services/tournament/'
LIFECYCLE = SERVICE + 'tournament_lifecycle_service.py'
TIMER = 'timer.resolve_pending_confirmations'
COMMAND = 'command.run_tournament_timers'
# Both actions accepted or refused, and a stored state like no order.
ORDER = r"^like no order; [^:]*: outcomes \['(?:ok|err)', '(?:ok|err)'\]"


def server_error(errors: str, *, order: bool = False) -> str:
    """The server errors named, the outcome line of such a run – and,
    with `order`, a state like no order, too."""
    pattern = (
        rf'^server error \w+: [\s\S]*(?:{errors})'  # the text spans lines
        r"|^like no order; [^:]*: outcomes \[[^\]]*'exception'"
    )
    return pattern + ('|' + ORDER if order else '')


def finding(
    number, summary, where, situation, pairs, pattern=ORDER, **kwargs
) -> KnownProofFinding:
    return KnownProofFinding(
        finding=number,
        summary=summary,
        where=where,
        applies=case_in(*(f'matrix.{situation}.{pair}' for pair in pairs)),
        pattern=pattern,
        **kwargs,
    )


# No finding is known. New findings go here, by finding, with
# `finding()`.
NEW_FINDINGS: tuple[KnownProofFinding, ...] = ()
