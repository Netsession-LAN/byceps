"""
The completeness proofs that measure below the level of a file or a
field: template blocks (N4), boundary values of number settings (N9),
form validation rules (N10), and time and random sites (N14).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .completeness_forms import boundary_values, field_rules, number_ranges
from .completeness_sources import module_of, template_name
from .determinism import AFTER, AT, BEFORE, SEEDED
from .dimensions import DIMENSIONS
from .inventory_static import ROOT
from .template_blocks import blocks
from .time_flow import classify
from .time_sites import COMPARISON


TECHNICAL_COLUMNS = frozenset({'id', 'party_id', 'created_at', 'updated_at'})
BOUNDARY_PHASES = (BEFORE, AT, AFTER)


def _proof(number, title, total, gaps, note='') -> dict:
    return {
        'number': number,
        'title': title,
        'total': total,
        'gaps': sorted(gaps),
        'note': note,
    }


# --- N4 -----------------------------------------------------------------


def n4_template_blocks(inputs) -> dict:
    rendered = inputs.evidence.get('templates', set())
    entered = inputs.evidence.get('template_blocks', set())
    gaps, total, block_count = [], 0, 0
    for path in inputs.inventory['templates']:
        source = (ROOT / path).read_text(encoding='utf-8')
        ids = blocks(source, path)
        total += len(ids)
        block_count += len(ids) - 1
        marker, block_ids = ids[0], ids[1:]
        if marker not in entered and template_name(path) not in rendered:
            gaps.append(f'{path}: never rendered')
        gaps += [f'{block_id}: never entered' for block_id in block_ids
                    if block_id not in entered]  # fmt: skip
    templates = len(inputs.inventory['templates'])
    open_templates = sum(1 for gap in gaps if gap.endswith('never rendered'))
    return _proof(
        'N4', 'Every template rendered, every block entered', total, gaps,
        f'{templates} templates ({open_templates} never rendered), '
        f'{block_count} blocks (if/elif/else/for/for-else, and the skip '
        'of every if without else)',
    )  # fmt: skip


# --- N9 -----------------------------------------------------------------


COMPUTED_PREFIX = 'builder_'


def n9_settings(inputs) -> dict:
    inventory = inputs.inventory
    columns = [
        column
        for column in inventory['tables']['tournaments']['columns']
        if column not in TECHNICAL_COLUMNS
    ]
    keys = set(columns + inventory['settings_keys'])
    # Values the stage builder computes are no input and no dimension
    # (one of the two exceptions, see `completeness.py`).
    computed = sorted(key for key in keys if key.startswith(COMPUTED_PREFIX))
    settings = sorted(keys - set(computed))
    ranges = number_ranges(inventory['forms'])
    gaps = []
    for key in settings:
        gaps += _setting_gaps(key, DIMENSIONS.get(key), ranges.get(key, set()))
    numbers = sum(1 for key in settings if key in ranges)
    return _proof(
        'N9', 'Every setting is a dimension (≥ 2 values, number bounds)',
        len(settings), gaps,
        f'{numbers} number settings need the values below, at and above '
        f'each bound the forms accept; {len(computed)} values computed by '
        'the stage builder (builder_*) excepted',
    )  # fmt: skip


def _setting_gaps(key, values, bounds) -> list[str]:
    if values is None:
        return [f'{key}: no dimension']
    gaps = []
    if len(values) < 2:
        gaps.append(f'{key}: only one value ({values[0]})')
    for lowest, highest in sorted(bounds, key=str):
        wanted = boundary_values((lowest, highest))
        missing = [v for v in wanted if str(v) not in values]
        if missing:
            gaps.append(
                f'{key}: bound values missing for {lowest}..{highest}: '
                + ', '.join(str(v) for v in missing)
            )
    return gaps


# --- N10 ----------------------------------------------------------------


def n10_form_rules(inputs) -> dict:
    seen = inputs.evidence.get('form_fields', set())
    gaps, total = [], 0
    for name, fields in inputs.inventory['forms'].items():
        form = module_of(name)
        for field_name in fields:
            total += 1
            if (form, field_name, 'valid') not in seen:
                gaps.append(f'{name}.{field_name}: never sent valid')
            for rule in field_rules(name, field_name):
                total += 1
                if (form, field_name, f'invalid:{rule}') not in seen:
                    gaps.append(
                        f'{name}.{field_name}: never rejected by {rule}'
                    )
    return _proof(
        'N10', 'Every form field valid, and invalid per rule', total, gaps,
        'one valid case per field and one rejected case per validation '
        'rule (validators and inline `validate_<field>`)',
    )  # fmt: skip


# --- N14 ----------------------------------------------------------------


def n14_time_and_chance(inputs) -> dict:
    inventory = inputs.inventory
    reads = inputs.evidence.get('clock_reads', set())
    draws = inputs.evidence.get('random_draws', set())
    gaps, comparisons = [], 0
    for site in inventory['time_sites']:
        if classify(site) != COMPARISON:
            continue
        comparisons += 1
        phases = {phase for read_site, phase in reads if read_site == site}
        missing = [p for p in BOUNDARY_PHASES if p not in phases]
        if missing:
            gaps.append(
                f'time {site}: not run {"/".join(missing)} the boundary'
            )
    for site in inventory['random_sites']:
        kinds = {kind for draw_site, kind in draws if draw_site == site}
        if kinds != {SEEDED}:
            state = 'never run' if not kinds else 'run without a fixed seed'
            gaps.append(f'random {site}: {state}')
    timestamps = len(inventory['time_sites']) - comparisons
    return _proof(
        'N14', 'Time and random sites at the boundary',
        comparisons + len(inventory['random_sites']), gaps,
        f'{comparisons} comparing time sites (one second before, at, '
        f'after), {timestamps} timestamp sites not counted (clock values '
        'followed into the called functions), '
        f'{len(inventory["random_sites"])} random sites with a fixed seed',
    )  # fmt: skip
