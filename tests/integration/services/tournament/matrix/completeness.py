"""
The completeness proofs N1–N18. Each proof
compares the inventory (`inventory_core.json`) with what the tests
demonstrably touched (evidence files of `evidence_recorder.py`,
`coverage.json` of a branch coverage run) and lists every gap.

What is not proven is a gap. There are only two exceptions: the bodies
of abstract methods (they can never run; N2, N3) and the settings the
stage builder computes (`builder_*`; N9). Proofs that
depend on parts not built yet (state × action matrix, permission
matrix, result book) report that as their gap.

Evaluate a run with::

    uv run python -m tests.integration.services.tournament.matrix.completeness \
        EVIDENCE_DIR COVERAGE_JSON [REPORT_JSON]

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import sys

from .completeness_checks import CHECKS, Inputs
from .inventory import load_target


@dataclass(frozen=True, kw_only=True)
class Proof:
    number: str
    title: str
    total: int | None  # `None`: cannot be counted yet
    gaps: list[str] = field(default_factory=list)
    note: str = ''

    @property
    def is_complete(self) -> bool:
        return self.total is not None and not self.gaps


def load_evidence(directory: Path) -> dict[str, set]:
    merged: dict[str, set] = {}
    for path in sorted(directory.glob('evidence-*.json')):
        data = json.loads(path.read_text(encoding='utf-8'))
        for name, items in data.items():
            merged.setdefault(name, set()).update(
                tuple(item) if isinstance(item, list) else item
                for item in items
            )
    return merged


def load_coverage(path: Path | None) -> dict | None:
    if path is None or not path.is_file():
        return None
    return json.loads(path.read_text(encoding='utf-8'))


def evaluate(evidence_dir: Path, coverage_path: Path | None) -> list[Proof]:
    inputs = Inputs(
        inventory=load_target(),
        evidence=load_evidence(evidence_dir),
        coverage=load_coverage(coverage_path),
    )
    return [Proof(**check(inputs)) for check in CHECKS]


def render(proofs: list[Proof]) -> str:
    lines = [
        '| No. | Proof | Total | Gaps | Note |',
        '|---|---|---|---|---|',
    ]
    for proof in proofs:
        total = '–' if proof.total is None else str(proof.total)
        open_count = (
            'not measurable' if proof.total is None else len(proof.gaps)
        )
        lines.append(
            f'| {proof.number} | {proof.title} | {total} | {open_count} '
            f'| {proof.note} |'
        )
    return '\n'.join(lines) + '\n'


def main(argv: list[str]) -> None:
    proofs = evaluate(Path(argv[1]), Path(argv[2]) if len(argv) > 2 else None)
    sys.stdout.write(render(proofs))
    if len(argv) > 3:
        Path(argv[3]).write_text(
            json.dumps([vars(p) for p in proofs], indent=1, ensure_ascii=False),
            encoding='utf-8',
        )


if __name__ == '__main__':
    main(sys.argv)
