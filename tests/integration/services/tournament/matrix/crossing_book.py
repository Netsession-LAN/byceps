"""
The result book of the crossing: every case of the cross product writes its
fixed number, its outcome and a checksum of its end state.

The book is an artifact of a run, not part of the repository: every
test process appends to a file of its own in the directory given by
`TOURNAMENT_RESULT_BOOK_DIR` (nothing is written without it). The
repository keeps, per subspace, the number of cases and a total
checksum over all of them (`crossing_book_summary.json`); after every
package they have to stay the same, except for the cases the package
announces as a change of behaviour.

A run that broke off can be continued: with
`TOURNAMENT_RESULT_BOOK_RESUME=1`, cases already in the book are
skipped.

Check a book and write the summary::

    uv run python -m tests.integration.services.tournament.matrix.crossing_book \
        BOOK_DIR [--write-summary]

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterable
from functools import cache
import hashlib
from datetime import datetime
import json
import os
from pathlib import Path
import sys


BOOK_VARIABLE = 'TOURNAMENT_RESULT_BOOK_DIR'
RESUME_VARIABLE = 'TOURNAMENT_RESULT_BOOK_RESUME'
SUMMARY_FILE = Path(__file__).with_name('crossing_book_summary.json')
# Books of later runs sort after earlier ones, so a case run again is
# read with its latest outcome.
_RUN_STAMP = datetime.now().strftime('%Y%m%d%H%M%S')


def checksum(state) -> str:
    """A checksum of an end state (anything JSON can write; sets and
    other values are written as sorted lists or text)."""
    text = json.dumps(state, sort_keys=True, default=_plain)
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _plain(value):
    if isinstance(value, set | frozenset):
        return sorted(_plain(item) for item in value)
    return str(value)


def book_dir() -> Path | None:
    directory = os.environ.get(BOOK_VARIABLE)
    return Path(directory) if directory else None


def write_entry(case_id: str, outcome: str, state) -> str:
    """Write the case into the book (if a book is kept) and return the
    checksum of its end state."""
    digest = checksum(state)
    directory = book_dir()
    if directory is not None:
        directory.mkdir(parents=True, exist_ok=True)
        line = json.dumps(
            {'case': case_id, 'outcome': outcome, 'checksum': digest}
        )
        path = directory / f'book-{_RUN_STAMP}-{os.getpid()}.jsonl'
        with path.open('a', encoding='utf-8') as book:
            book.write(line + '\n')
    return digest


def is_resumed_and_done(case_id: str) -> bool:
    """In a resumed run, a case is skipped once the book has it without
    an unexplained violation."""
    if os.environ.get(RESUME_VARIABLE) != '1':
        return False
    directory = book_dir()
    return directory is not None and case_id in _done_cases(directory)


@cache
def _done_cases(directory: Path) -> frozenset[str]:
    return frozenset(
        case_id
        for case_id, entry in read_book(directory).items()
        if not entry['outcome'].startswith('violated')
    )


def read_book(directory: Path) -> dict[str, dict]:
    """Case ID → its entry (the last one, if a case ran twice)."""
    entries: dict[str, dict] = {}
    for path in sorted(directory.glob('book-*.jsonl')):
        for line in path.read_text(encoding='utf-8').splitlines():
            if line.strip():
                entry = json.loads(line)
                entries[entry['case']] = entry
    return entries


def summarize(
    entries: dict[str, dict], expected: dict[str, Iterable[str]]
) -> dict[str, dict]:
    """Per subspace: expected cases, cases in the book, the missing
    ones, the outcomes, and the total checksum (over the cases in the
    order of their numbers)."""
    summary = {}
    for subspace, case_ids in expected.items():
        ids = list(case_ids)
        present = [case_id for case_id in ids if case_id in entries]
        outcomes: dict[str, int] = {}
        for case_id in present:
            kind = entries[case_id]['outcome'].split(':', 1)[0]
            outcomes[kind] = outcomes.get(kind, 0) + 1
        total = hashlib.sha256()
        for case_id in present:
            total.update(f'{case_id}={entries[case_id]["checksum"]};'.encode())
        summary[subspace] = {
            'cases': len(ids),
            'in_book': len(present),
            'missing': [case_id for case_id in ids if case_id not in entries],
            'outcomes': dict(sorted(outcomes.items())),
            'checksum': total.hexdigest(),
        }
    return summary


def book_gaps(directory: Path | None) -> tuple[int, list[str]]:
    """N16: every case the generator gives is in the book, and the
    total checksums equal the ones kept in the repository."""
    from .crossing import case_ids_by_subspace

    expected = case_ids_by_subspace()
    total = sum(len(ids) for ids in expected.values())
    if directory is None or not directory.is_dir():
        return total, [f'{BOOK_VARIABLE} does not name a book']
    summary = summarize(read_book(directory), expected)
    kept = load_summary()
    gaps = []
    for subspace, part in summary.items():
        missing = part['missing']
        if missing:
            shown = ', '.join(missing[:5])
            gaps.append(
                f'{subspace}: {len(missing)} of {part["cases"]} cases not in '
                f'the book (first: {shown})'
            )
        if subspace in kept and not part['missing']:
            if kept[subspace]['checksum'] != part['checksum']:
                gaps.append(
                    f'{subspace}: total checksum differs from the one kept '
                    'in the repository (changed behaviour?)'
                )
    return total, gaps


def load_summary() -> dict:
    if not SUMMARY_FILE.is_file():
        return {}
    return json.loads(SUMMARY_FILE.read_text(encoding='utf-8'))


def write_summary(summary: dict[str, dict]) -> None:
    kept = {
        subspace: {
            'cases': part['cases'],
            'outcomes': part['outcomes'],
            'checksum': part['checksum'],
        }
        for subspace, part in summary.items()
    }
    SUMMARY_FILE.write_text(
        json.dumps(kept, indent=2, sort_keys=True) + '\n', encoding='utf-8'
    )


def main(argv: list[str]) -> None:
    from .crossing import case_ids_by_subspace

    directory = Path(argv[1])
    summary = summarize(read_book(directory), case_ids_by_subspace())
    for subspace, part in summary.items():
        missing = len(part['missing'])
        print(
            f'{subspace}: {part["in_book"]} of {part["cases"]} in the book, '
            f'{missing} missing, outcomes {part["outcomes"]}, '
            f'checksum {part["checksum"][:16]}'
        )
    if '--write-summary' in argv:
        write_summary(summary)


if __name__ == '__main__':
    main(sys.argv)
