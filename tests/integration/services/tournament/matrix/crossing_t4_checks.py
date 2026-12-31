"""
Crossing, subspace T4: what is checked after a tournament was played
through, besides the invariants 0–8 – the order of the ranking,
recomputed from the matches by the rules of the user guide
(`formats.rst`, "Rankings and Tiebreakers"), and the pages of the site
for the format (overview, bracket and boards, matches, preliminaries,
ranking, participants, every stage's first and last match, the
timetable).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
import re

from sqlalchemy import update

from byceps.database import db
from byceps.services.site.dbmodels import DbSite
from byceps.services.tournament.models import StageType
from byceps.services.tournament.stage_builder_settings import (
    is_stage_builder_v1_main_stage,
)

from .cases import REMOVED_BEFORE_OWN_MATCH, WITHDRAWN_BEFORE_START
from .formats import PLANNER
from .invariant_parts import (
    dropped_during_play,
    eligible_participant_ids,
    expected_follow_up_count,
    played_stages,
    source_stage_ids,
    stage_participant_ids,
)
from .lifecycle import Record
from .permission_requests import BASE_URLS


BRACKETS = frozenset(
    {
        StageType.single_elimination,
        StageType.double_elimination,
        StageType.ffa_flatout2_single_elimination,
    }
)
BY_RECORD = frozenset({StageType.league, StageType.swiss})
SITE = BASE_URLS['site'] + '/tournaments'


# --- applicability ----------------------------------------------------------


_BEFORE_PLAY = frozenset({WITHDRAWN_BEFORE_START, REMOVED_BEFORE_OWN_MATCH})


def too_few_to_play(record: Record) -> bool:
    """Fewer than two entrants are left after the dropouts before their
    first match: no stage can be played through (a stage needs at least
    two participants), so the case does not apply."""
    return _ready_count(record) < 2


def _ready_count(record: Record) -> int:
    """The entrants that are ready and checked in when the first stage
    gets generated, less who left before their first match."""
    return sum(
        1
        for e in record.entrants
        if e.dropout not in _BEFORE_PLAY and not e.missed_checkin and e.ready
    )


_TOO_FEW = re.compile(
    r'^(?:generate )?(?P<stage>.+?): (?:At least \d+ participants are '
    r'required|Too few qualified participants for this stage)'
)


def without_small_field_refusals(record: Record, errors: list[str]) -> list:
    """Generating a stage is refused as the guide says when dropouts
    left it fewer than two participants: of the field, or of its
    qualifiers (a dropped qualifier leaves an empty place)."""
    return [e for e in errors if not _refused_for_too_few(record, e)]


def _refused_for_too_few(record: Record, error: str) -> bool:
    match = _TOO_FEW.match(error)
    if match is None:
        return False
    stage = next((s for s in record.stages if s.name == match['stage']), None)
    if stage is None:
        return False
    dropped = dropped_during_play(record)
    sources = source_stage_ids(stage, record)
    if not sources:
        left = set(eligible_participant_ids(record)) - dropped
        return len(left) < 2
    expected = expected_follow_up_count(record, stage)
    if expected is None:
        return False
    source_ids = {
        pid for s in sources for pid in stage_participant_ids(record, s)
    }
    if (stage.settings or {}).get('participant_source_mode') == (
        'stage_match_qualifiers'
    ):
        return expected < 2  # dropped qualifiers are already left out
    return expected - len(dropped & source_ids) < 2


# --- ranking ----------------------------------------------------------------


def ranking_violations(record: Record) -> list[str]:
    """For a closed tournament with a single played and finished stage:
    the ranking follows how far a participant got (brackets), the record
    (league, Swiss: more wins, then fewer losses), the last round
    reached and then the place in that match (FFA single elimination),
    or the placement in the one match (FFA simple)."""
    stages = played_stages(record)
    if record.final_status != 'closed' or len(stages) != 1:
        return []
    stage = stages[0]
    if _unfinished(record, stage):
        return []  # a known finding stopped the stage (see the rules)
    # Who dropped out has no place the format gives (see the rules).
    dropped = dropped_during_play(record)
    ranked = [
        row['participant_id']
        for row in record.ranking_rows
        if row['participant_id'] not in dropped
    ]
    if stage.type in BRACKETS:
        key = _last_round(record)
        return _monotone(ranked, key, 'got less far', descending=True)
    if stage.type in BY_RECORD:
        wins, losses = _record(record)
        key = {pid: (wins[pid], -losses[pid]) for pid in ranked}
        return _monotone(ranked, key, 'has a worse record', descending=True)
    if stage.type == StageType.ffa_single_elimination:
        key = _round_then_placement(record)
        return _monotone(ranked, key, 'got less far', descending=True)
    if stage.type == StageType.ffa_simple:
        return _single_match_order(record, ranked)
    return []


def _unfinished(record: Record, stage) -> bool:
    return any(
        match.participant_ids and match.state != 'completed'
        for match in record.matches_of(stage.id)
    )


def _round_then_placement(record: Record) -> dict:
    """Per participant: the last round it played, then its place in
    that match (negated, so that larger is better throughout) – the
    last round orders the front places, who left earlier follows by
    round, then by place in the match."""
    reached: dict = {}
    for match in record.matches:
        if not match.has_result or not match.ranking:
            continue
        slots = dict(match.slots)
        for slot_no, place in match.ranking.get('placements', {}).items():
            pid = slots.get(int(slot_no))
            if pid is None:
                continue
            reached[pid] = max(
                reached.get(pid, (0, 0)), (match.round_no, -place)
            )
    return reached


def _last_round(record: Record) -> dict:
    last: dict = {}
    for match in record.matches:
        if len(match.participant_ids) < 2 or not match.has_result:
            continue
        for pid in match.participant_ids:
            last[pid] = max(last.get(pid, 0), match.round_no)
    return last


def _record(record: Record) -> tuple[Counter, Counter]:
    wins, losses = Counter(), Counter()
    for match in record.matches:
        if len(match.participant_ids) < 2 or not match.has_result:
            continue
        for pid in match.participant_ids:
            if pid == match.winner_id:
                wins[pid] += 1
            else:
                losses[pid] += 1
    return wins, losses


def _monotone(ranked: list, key: dict, what: str, *, descending) -> list[str]:
    for index in range(1, len(ranked)):
        above, below = ranked[index - 1], ranked[index]
        a, b = key.get(above), key.get(below)
        if a is None or b is None:
            continue
        if (descending and b > a) or (not descending and b < a):
            return [f'rank {index + 1} {what} than rank {index} ({b} vs {a})']
    return []


def _single_match_order(record: Record, ranked: list) -> list[str]:
    matches = [m for m in record.matches if m.has_result and m.ranking]
    if len(matches) != 1:
        return []
    placements = matches[0].ranking.get('placements', {})
    order = sorted(
        (int(slot_no) for slot_no in placements if str(slot_no).isdigit()),
        key=lambda slot_no: placements[str(slot_no)],
    )
    slots = dict(matches[0].slots)
    expected = [
        slots[slot_no]
        for slot_no in order
        if slot_no in slots and slots[slot_no] in ranked
    ]
    if ranked[: len(expected)] != expected:
        return ['the ranking does not follow the placements of the match']
    return []


# --- pages ------------------------------------------------------------------


@contextmanager
def site_showing(site_id, party_id) -> Iterator[None]:
    """Let the site show the party of the case for a while."""
    db_site = db.session.get(DbSite, site_id)
    previous = db_site.party_id
    _set_party(site_id, party_id)
    try:
        yield
    finally:
        _set_party(site_id, previous)


def _set_party(site_id, party_id) -> None:
    db.session.execute(
        update(DbSite).where(DbSite.id == site_id).values(party_id=party_id)
    )
    db.session.commit()


def planned_preliminary_played(record: Record) -> bool:
    """The stage builder planned a preliminary, and it was played (also
    when the tournament was canceled before the main stage)."""
    core = record.case.core
    if core.setup != PLANNER or core.prelim is None or len(record.stages) < 2:
        return False
    last = max(stage.order_no for stage in record.stages)
    return any(stage.order_no < last for stage in played_stages(record))


def planned_preliminary_shown(record: Record) -> bool:
    """The stage builder planned a preliminary, and it is played: it was
    drawn, or more participants are ready than the main stage has
    places. If they fit into the main stage, no preliminary round is
    played (formats.rst, "Adding Stages")."""
    if not _plans_preliminary(record):
        return False
    main = _builder_main_stage(record)
    if main is None or _has_matches_besides(record, main):
        return True  # drawn
    size = (main.settings or {}).get('builder_main_stage_size')
    return size is None or _ready_count(record) > int(size)


def _plans_preliminary(record: Record) -> bool:
    core = record.case.core
    return (
        core.setup == PLANNER
        and core.prelim is not None
        and len(record.stages) >= 2
    )


def _has_matches_besides(record: Record, stage) -> bool:
    return any(match.stage_id != stage.id for match in record.matches)


def _builder_main_stage(record: Record):
    return next(
        (s for s in record.stages if is_stage_builder_v1_main_stage(s)),
        None,
    )


def page_calls(record: Record) -> list[tuple[str, str, set[int]]]:
    """(name, address, accepted status codes) of the pages to visit."""
    slug = record.tournament.slug
    # The page exists for every preliminary of the stage builder that is
    # played (before the drawing it shows the plan); otherwise, also
    # when everyone fits into the main stage, it leads to the overview.
    has_preliminary = planned_preliminary_shown(record)
    calls = [
        ('overview', f'{SITE}/{slug}', {200}),
        ('bracket', f'{SITE}/{slug}/bracket', {200}),
        ('matches', f'{SITE}/{slug}/matches', {200}),
        ('preliminaries', f'{SITE}/{slug}/preliminaries',
            {200} if has_preliminary else {302}),
        ('ranking', f'{SITE}/{slug}/ranking', {200}),
        ('participants', f'{SITE}/{slug}/participants', {200}),
        ('timetable', f'{SITE}/timetable', {200}),
    ]  # fmt: skip
    for match_id in _first_and_last_matches(record):
        calls.append(('match', f'{SITE}/{slug}/matches/{match_id}', {200}))
    return calls


def _first_and_last_matches(record: Record) -> list:
    chosen = []
    for stage in played_stages(record):
        matches = sorted(
            record.matches_of(stage.id), key=lambda m: (m.round_no, m.match_no)
        )
        for match in {matches[0].id: None, matches[-1].id: None}:
            chosen.append(match)
    return chosen


def page_violations(client, record: Record) -> list[str]:
    violations = []
    for name, address, accepted in page_calls(record):
        response = client.get(address)
        if response.status_code not in accepted:
            violations.append(
                f'page {name}: status {response.status_code}, expected '
                f'{sorted(accepted)}'
            )
    return violations
