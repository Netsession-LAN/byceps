"""
The invariants every lifecycle has to satisfy. Each check returns the
violations it found (empty if none).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import timedelta

from byceps.services.tournament.models import (
    MatchState,
    ParticipantStatus,
    StageType,
    TeamMemberRole,
)

from .driver_setup import MATCH_DURATION_MINUTES
from .expectations import (
    bracket_size,
    expected_bye_count,
    KNOCKOUT_TYPES,
)
from .invariant_coins import check_coins
from .invariant_parts import (
    dropped_during_play,
    eligible_participant_ids,
    expected_follow_up_count,
    is_fixed_field_stage,
    expected_stage_matches,
    played_stages,
    source_stage_ids,
    stage_participant_ids,
    swiss_violations,
)
from .lifecycle import Record
from .world import drawn_by_hand


Check = Callable[[Record], list[str]]


def check_lifecycle(record: Record) -> list[str]:
    """0 – The lifecycle ran without unexpected errors and ended with a
    closed tournament (or the expected cancellation)."""
    violations = list(record.errors)
    expected_status = 'canceled' if record.canceled_on_purpose else 'closed'
    if record.final_status != expected_status:
        violations.append(f'tournament ends as {record.final_status}')
    return violations


def check_no_hanging_match(record: Record) -> list[str]:
    """1 – Every match is completed, or belongs to a stage that was
    never played."""
    if record.final_status != 'closed':
        return []  # a canceled tournament leaves its matches as they are
    played = {stage.id for stage in played_stages(record)}
    stage_names = {stage.id: stage.name for stage in record.stages}
    return [
        f'{stage_names[m.stage_id]} R{m.round_no} M{m.match_no} is {m.state}'
        f' with {len(m.participant_ids)} participant(s)'
        for m in record.matches
        if m.state != MatchState.completed.value and m.stage_id in played
    ]


def check_rounds_and_match_counts(record: Record) -> list[str]:
    """2 – Nobody plays twice in a round; the number of played matches
    of a stage is the one the format rules give."""
    violations = []
    complete = record.final_status == 'closed'
    for stage in played_stages(record):
        matches = record.matches_of(stage.id)
        for (round_no,), ids in _ids_by_round(matches).items():
            twice = [pid for pid, n in Counter(ids).items() if n > 1]
            if twice:
                violations.append(
                    f'{stage.name} R{round_no}: {len(twice)} participant(s)'
                    ' twice'
                )
        if complete:  # a canceled tournament did not play every match
            violations += _match_count_violations(record, stage, matches)
    return violations


def _match_count_violations(record: Record, stage, matches) -> list[str]:
    violations = []
    played = sum(
        1 for m in matches if len(m.participant_ids) >= 2 and m.has_result
    )
    expected = expected_stage_matches(stage, matches)
    if expected is not None and played not in expected:
        violations.append(
            f'{stage.name} ({stage.type.value}, '
            f'{len(stage_participant_ids(record, stage.id))} '
            f'participants): {played} played matches, '
            f'expected {sorted(expected)}'
        )
    if stage.type == StageType.swiss:
        violations += swiss_violations(
            stage, matches, frozenset(dropped_during_play(record))
        )
    return violations


def _ids_by_round(matches) -> dict:
    ids = defaultdict(list)
    for match in matches:
        ids[(match.round_no,)].extend(match.participant_ids)
    return ids


def check_byes(record: Record) -> list[str]:
    """3 – A knockout stage has bracket size minus participants byes, and
    they go to the best seeds (stages over the whole field)."""
    violations = []
    seed_order = eligible_participant_ids(record)
    for stage in played_stages(record):
        if stage.type not in KNOCKOUT_TYPES:
            continue
        ids = stage_participant_ids(record, stage.id)
        byes = _bye_recipients(record.matches_of(stage.id), ids)
        expected = expected_bye_count(stage.type, len(ids))
        if len(byes) != expected:
            violations.append(
                f'{stage.name}: {len(byes)} byes for {len(ids)} participants '
                f'(bracket {bracket_size(len(ids))}), expected {expected}'
            )
        elif not source_stage_ids(stage) and set(ids) == set(seed_order):
            best = set(seed_order[:expected])
            if set(byes) != best:
                violations.append(
                    f'{stage.name}: byes went to seeds '
                    f'{sorted(seed_order.index(p) + 1 for p in byes)}, '
                    f'expected 1..{expected}'
                )
    return violations


def _bye_recipients(matches, participant_ids) -> list:
    """Participants whose first match had no opponent, or who skip the
    first round."""
    first_round = min((m.round_no for m in matches), default=1)
    recipients = []
    for pid in participant_ids:
        own = sorted(
            (m for m in matches if pid in m.participant_ids),
            key=lambda m: (m.round_no, m.match_no),
        )
        first = own[0]
        if first.round_no > first_round or len(first.participant_ids) < 2:
            recipients.append(pid)
    return recipients


def check_follow_up_participants(record: Record) -> list[str]:
    """4 – Every stage has the expected participants: the whole field
    exactly (alone, or split into groups), or the expected number of
    qualifiers from its sources; nobody twice, nobody silently missing."""
    eligible = set(eligible_participant_ids(record))
    # A stage generated after a dropout goes without the dropped one.
    dropped = dropped_during_play(record)
    played_ids = {stage.id for stage in played_stages(record)}
    violations = []
    groups = []
    for stage in played_stages(record):
        ids = stage_participant_ids(record, stage.id)
        sources = [
            s for s in source_stage_ids(stage, record) if s in played_ids
        ]
        if is_fixed_field_stage(stage):
            groups.extend(ids)
        elif not sources:
            if set(ids) not in (eligible, eligible - dropped):
                violations.append(
                    f'{stage.name}: {len(ids)} participants, '
                    f'expected the {len(eligible)} eligible ones'
                )
        else:
            violations += _qualifier_violations(record, stage, ids, sources)
    if groups and (len(groups) != len(set(groups)) or set(groups) != eligible):
        violations.append(
            f'groups hold {len(groups)} places for {len(eligible)} eligible'
        )
    return violations + _dropped_in_follow_up(record)


def _dropped_in_follow_up(record: Record) -> list[str]:
    """Whoever dropped out during the tournament does not get into a
    stage that is generated later, from the qualifiers of played
    stages (a planned preliminary left out for a small field leaves the
    main stage drawn from the field before anyone dropped out)."""
    dropped = {e.participant_id for e in record.entrants if e.dropout}
    played_ids = {stage.id for stage in played_stages(record)}
    return [
        f'{stage.name}: a dropped-out entrant got in'
        for stage in played_stages(record)
        if set(source_stage_ids(stage, record)) & played_ids
        and dropped & set(stage_participant_ids(record, stage.id))
    ]


def _qualifier_violations(record, stage, ids, sources) -> list[str]:
    violations = []
    expected = expected_follow_up_count(record, stage)
    # A dropped qualifier leaves an empty place, nobody moves up.
    dropped = len(dropped_during_play(record) & _ids_of(record, sources))
    allowed = (
        None if expected is None else range(expected - dropped, expected + 1)
    )
    if allowed is not None and len(ids) not in allowed:
        violations.append(
            f'{stage.name}: {len(ids)} qualifiers, expected {expected}'
        )
    if not set(ids) <= _ids_of(record, sources):
        violations.append(f'{stage.name}: qualifier not from a source')
    return violations


def _ids_of(record: Record, stage_ids) -> set:
    return {
        pid for sid in stage_ids for pid in stage_participant_ids(record, sid)
    }


def check_ranking(record: Record) -> list[str]:
    """5 – The ranking has only participants who were drawn, places
    without gaps, and the winner of the final on top."""
    if record.final_status != 'closed':
        return []
    if not record.ranking_rows:
        return ['no ranking']
    drawn = {pid for m in record.matches for pid in m.participant_ids}
    violations = []
    undrawn = [
        row.get('name')
        for row in record.ranking_rows
        if row.get('participant_id') not in drawn
    ]
    if undrawn:
        violations.append(f'ranked without being drawn: {undrawn}')
    violations += _rank_gaps(record.ranking_rows)
    champion = _champion(record)
    top = record.ranking_rows[0].get('participant_id')
    if champion is not None and top != champion:
        violations.append('rank 1 is not the winner of the final')
    return violations


def _rank_gaps(rows) -> list[str]:
    ranks = [row.get('rank') for row in rows]
    for index, rank in enumerate(ranks):
        if index and rank == ranks[index - 1]:
            continue
        if rank != index + 1:
            return [f'ranks {ranks} have a gap']
    return []


def _champion(record: Record):
    stages = played_stages(record)
    if not stages:
        return None
    if _follow_up_never_played(record, stages):
        return None  # the tournament stopped before its final
    last = max(stages, key=lambda stage: stage.order_no)
    matches = [
        m for m in record.matches_of(last.id) if len(m.participant_ids) >= 2
    ]
    if not matches:
        return None
    if any(m.state != 'completed' for m in matches):
        return None  # the stage stopped before its final
    if last.type == StageType.single_elimination:
        losers = {
            pid
            for m in matches
            for pid in m.participant_ids
            if pid != m.winner_id
        }
        unbeaten = [
            pid
            for pid in stage_participant_ids(record, last.id)
            if pid not in losers
        ]
        return unbeaten[0] if len(unbeaten) == 1 else None
    # An FFA single elimination stage ranks by points, not by the final
    # (`formats.rst`, "Rankings and Tiebreakers").
    if last.type in KNOCKOUT_TYPES or last.type in {
        StageType.ffa_simple,
        StageType.ffa_flatout2_single_elimination,
    }:
        last_round = max(m.round_no for m in matches)
        finals = [m for m in matches if m.round_no == last_round]
        # Parallel matches in the last round have no single champion.
        return finals[0].winner_id if len(finals) == 1 else None
    return None


def _follow_up_never_played(record: Record, stages) -> bool:
    """A stage that takes the qualifiers of played stages was never
    played."""
    played_ids = {stage.id for stage in stages}
    return any(
        stage.id not in played_ids
        and set(source_stage_ids(stage, record)) & played_ids
        for stage in record.stages
    )


ALLOWED_TRANSITIONS = frozenset(
    {
        ('created', 'pending'),
        ('created', 'ready'),
        ('created', 'completed'),
        ('pending', 'ready'),
        ('pending', 'completed'),
        ('pending', 'deleted'),
        ('ready', 'pending'),
        ('ready', 'completed'),
        ('ready', 'pending_confirmation'),
        ('ready', 'needs_admin_review'),
        ('ready', 'disputed'),
        ('ready', 'deleted'),
        # A disqualification flags every open match of the entrant,
        # including those still waiting for their opponents.
        ('pending', 'needs_admin_review'),
        ('pending_confirmation', 'completed'),
        ('pending_confirmation', 'needs_admin_review'),
        ('pending_confirmation', 'disputed'),
        ('needs_admin_review', 'completed'),
        ('needs_admin_review', 'disputed'),
        ('disputed', 'completed'),
        ('completed', 'ready'),
        ('completed', 'pending'),
    }
)
# Only the admin form sets this by hand; nothing in a lifecycle does.
WRITERLESS_PARTICIPANT_STATUSES = {
    ParticipantStatus.locked.value,
}


def check_states(record: Record) -> list[str]:
    """7 – Only allowed transitions; values without a writer never
    show up."""
    violations = [
        f'transition {old} -> {new}'
        for old, new in sorted(record.transitions - ALLOWED_TRANSITIONS)
    ]
    statuses = {p.status.value for p in record.participants}
    if statuses & WRITERLESS_PARTICIPANT_STATUSES:
        violations.append(f'participant statuses {sorted(statuses)}')
    if TeamMemberRole.substitute.value in record.team_roles:
        violations.append('team member with role substitute')
    expected_statuses = ['draft', 'live'] + (
        ['canceled'] if record.canceled_on_purpose else ['closed']
    )
    if list(record.statuses_seen) != expected_statuses:
        violations.append(f'tournament statuses {record.statuses_seen}')
    return violations


def check_times(record: Record) -> list[str]:
    """8 – No round of a stage drawn automatically is scheduled before
    its source stages end. A stage drawn by hand is scheduled from the
    start of the tournament (`formats.rst`, "Timetable"), so it is not
    checked here."""
    starts, ends = _stage_times(record)
    names = {stage.id: stage.name for stage in record.stages}
    violations = []
    for stage in played_stages(record):
        if drawn_by_hand(stage.id) in record.facts or stage.id not in starts:
            continue
        violations += [
            f'{stage.name} starts {starts[stage.id]:%d.%m. %H:%M}'
            f' before {names[source_id]} ends {ends[source_id]:%d.%m. %H:%M}'
            for source_id in source_stage_ids(stage, record)
            if source_id in ends and starts[stage.id] < ends[source_id]
        ]
    return violations


def _stage_times(record: Record) -> tuple[dict, dict]:
    """The scheduled start and end of every played stage with times."""
    duration = timedelta(minutes=MATCH_DURATION_MINUTES)
    starts, ends = {}, {}
    for stage in played_stages(record):
        times = [m.scheduled_at for m in record.matches_of(stage.id)]
        times = [t for t in times if t is not None]
        if times:
            starts[stage.id] = min(times)
            ends[stage.id] = max(times) + duration
    return starts, ends


INVARIANTS: dict[str, Check] = {
    'inv0_lifecycle': check_lifecycle,
    'inv1_no_hanging_match': check_no_hanging_match,
    'inv2_round_match_counts': check_rounds_and_match_counts,
    'inv3_byes': check_byes,
    'inv4_follow_up_participants': check_follow_up_participants,
    'inv5_ranking': check_ranking,
    'inv6_coins': check_coins,
    'inv7_states': check_states,
    'inv8_times': check_times,
}
