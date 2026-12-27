"""
Overview of the matrix as Markdown: every combination, valid or
invalid with the reason, and the number of cases per layer.

Write it with::

    uv run python -m tests.integration.services.tournament.matrix.overview \
        tests/integration/services/tournament/matrix/matrix_overview.md

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from pathlib import Path
import sys

from .cases import layer_a_cases, layer_b_cases, layer_c_cases
from .expectations import participant_counts
from .formats import (
    all_verdicts,
    can_start_by_rule,
    is_by_hand_allowed,
    short_name,
    Verdict,
)
from .known_failures import KNOWN_FAILURES
from .measurements import (
    load as load_measurements,
    render as render_measurements,
)


OVERVIEW_FILE = Path(__file__).with_name('matrix_overview.md')


def render_overview(*, with_layer_c: bool = True) -> str:
    verdicts = all_verdicts()
    lines = [
        '# Tournament system – combination matrix',
        '',
        _counts_table(verdicts, with_layer_c=with_layer_c),
        '',
        '## Combinations',
        '',
        (
            '| Core | Mode | Setup | Preliminary | Source | Main stage '
            '| valid | Form | Pair rule | Reason '
            '| Participant counts (layer A) |'
        ),
        '|---|---|---|---|---|---|---|---|---|---|---|',
    ]
    lines += [_verdict_line(verdict) for verdict in verdicts]
    lines += ['', '## Known violations (xfail)', '']
    lines += [
        f'- **{known.finding}** (`{known.invariant}`): {known.summary}'
        for known in KNOWN_FAILURES
    ]
    lines += ['', '## Measured (cases per finding, time per layer)', '']
    lines += render_measurements(load_measurements())
    return '\n'.join(lines) + '\n'


def _counts_table(verdicts: tuple[Verdict, ...], *, with_layer_c: bool) -> str:
    valid = sum(1 for verdict in verdicts if verdict.valid)
    layer_c = len(layer_c_cases()) if with_layer_c else '–'
    return '\n'.join(
        [
            '| Size | Count |',
            '|---|---|',
            f'| Combinations | {len(verdicts)} |',
            f'| valid (cores) | {valid} |',
            f'| invalid | {len(verdicts) - valid} |',
            f'| Layer A (cores × boundary counts) | {len(layer_a_cases())} |',
            (
                '| Short version (layer A, 2^n and 2^n+1) | '
                f'{sum(1 for case in layer_a_cases() if case.is_short)} |'
            ),
            f'| Layer B (pairwise) | {len(layer_b_cases())} |',
            f'| Layer C (triples, nightly) | {layer_c} |',
        ]
    )


def _verdict_line(verdict: Verdict) -> str:
    core = verdict.core
    counts = (
        ', '.join(str(n) for n in participant_counts(core))
        if verdict.valid
        else ''
    )
    prelims = [short_name(t) for t in (core.second_prelim, core.prelim) if t]
    return (
        f'| `{core.id}` | {core.mode.value} | {core.setup} '
        f'| {" + ".join(prelims) or "–"} | {core.source} '
        f'| {short_name(core.main)} | {"yes" if verdict.valid else "no"} '
        f'| {"yes" if core.form_reachable else "no (service only)"} '
        f'| {_pair_rule(verdict)} | {verdict.reason or ""} | {counts} |'
    )


def _pair_rule(verdict: Verdict) -> str:
    if not verdict.valid:
        return ''
    core = verdict.core
    if is_by_hand_allowed(core) and can_start_by_rule(core):
        return 'can be created'
    return 'existing only'


def main(argv: list[str]) -> None:
    text = render_overview()
    if len(argv) > 1:
        Path(argv[1]).write_text(text, encoding='utf-8', newline='\n')
    else:
        sys.stdout.write(text)


if __name__ == '__main__':
    main(sys.argv)
