"""
The findings of the proof tests N10, N12 and N14, each as a narrow
rule: which cases, which violation, where the cause is.
Mechanism and strictness: `proof_known.py`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .proof_known import case_in, KnownProofFinding


FORM_FINDINGS: tuple[KnownProofFinding, ...] = ()


def _integrity(constraint: str, serial: str) -> str:
    """The two lines of a lost check-then-insert race: the exception
    of the later action, and its outcome next to the serial one."""
    return (
        rf'^server error IntegrityError: .*"{constraint}"'
        rf"|^outcomes \['exception', 'ok'\], one after the other "
        rf"\['{serial}', 'ok'\]$"
    )


def _unique_finding(
    finding, rule, summary, where, constraint, serial, *, intermittent=False
):
    return KnownProofFinding(
        finding=finding,
        summary=summary,
        where=where,
        applies=case_in(*(f'unique.{r}' for r in rule)),
        pattern=_integrity(constraint, serial),
        intermittent=intermittent,
    )


SERVICE = 'byceps/services/tournament/'
CONCURRENCY_FINDINGS: tuple[KnownProofFinding, ...] = (
    _unique_finding(
        'logo-asset-id-race',
        [
            'tournament_logo_assets: unique(party_id, filename)',
            'tournament_sponsor_logo_assets: unique(party_id, filename)',
            'tournament_team_logo_assets: unique(party_id, filename)',
        ],
        'two uploads that draw the same asset ID (forced; a fresh UUID '
        'makes it practically impossible) both pass the file check: the '
        'later one ends in a server error instead of "This logo file '
        'already exists." (not in every run: 2 of 8 runs on 2026-12-24 '
        'missed it for one or two kinds of logo; a justified exception)',
        SERVICE + 'logo_asset_files.py:86-96, logo_service.py:72-90',
        r'tournament_(sponsor_|team_)?logo_assets_pkey',
        'err',
        intermittent=True,
    ),
)
PAIR_PATTERN = r'^(server error \w+|like no order; )'


def _pair_finding(
    finding, cases, summary, where, *, intermittent=False
) -> KnownProofFinding:
    return KnownProofFinding(
        finding=finding,
        summary=summary,
        where=where,
        applies=case_in(*(f'pair.{case}' for case in cases)),
        pattern=PAIR_PATTERN,
        intermittent=intermittent,
    )


# A rule is removed once its finding is fixed (after several runs
# without it, for an intermittent one). New findings go here, by
# finding, with `_pair_finding()`.
PAIR_FINDINGS: tuple[KnownProofFinding, ...] = ()

TIME_FINDINGS: tuple[KnownProofFinding, ...] = ()
