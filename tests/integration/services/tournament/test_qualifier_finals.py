"""
A stage filled with the qualifiers of several stages is drawn as soon as
the last of them is completed – with `auto_generate` only –, seeded by
rank, with byes for the places a source stage could not fill.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

import pytest

from byceps.services.tournament import generation_participants, match_queries
from byceps.services.tournament.qualifier_finals.seeding import seed_by_rank
from byceps.services.tournament.stage_ranking import (
    get_ranked_participant_ids_for_stage,
)

from .qualifier_finals_helpers import (
    complete_stage,
    drawn_participant_ids,
    make_qualifier_field,
    match_count,
)


AUTOMATIC = {'auto_generate': True, 'qualifier_seeding': 'by_rank'}


def _qualifiers_by_rank(party, field, top_n):
    return seed_by_rank(
        [
            get_ranked_participant_ids_for_stage(
                source.id, field.tournament.id
            ).unwrap()[:top_n]
            for source in field.sources
        ]
    )


def _complete_sources(party, field, admin_user):
    for source in field.sources:
        complete_stage(party, field.tournament, source.id, admin_user)


@pytest.mark.parametrize('source_count', [2, 3, 4])
@pytest.mark.parametrize('with_byes', [False, True])
def test_drawn_when_the_last_source_is_completed(
    admin_app,
    party,
    admin_user,
    make_user,
    make_ticket_category,
    source_count,
    with_byes,
):
    """The last source has two players, but three qualify per source:
    with byes, it gives both; without, the draw is refused."""
    sizes = [4] * (source_count - 1) + [2]
    field = make_qualifier_field(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        sizes=sizes,
        top_n=3,
        fill_missing_with_byes=with_byes,
        **AUTOMATIC,
    )

    for source in field.sources[:-1]:
        complete_stage(party, field.tournament, source.id, admin_user)
    assert match_count(field.final.id) == 0  # still waits for the last one
    complete_stage(party, field.tournament, field.sources[-1].id, admin_user)

    if not with_byes:
        assert match_count(field.final.id) == 0
        return
    expected = _qualifiers_by_rank(party, field, 3)
    assert len(expected) == 3 * source_count - 1
    assert drawn_participant_ids(field.final.id) == set(expected)
    seeded = generation_participants.get_stage_generation_participants(
        party.id, field.tournament.id, field.final.id
    ).unwrap()
    assert [participant.id for participant in seeded] == expected


def test_without_the_switch_the_stage_waits_for_the_draw_by_hand(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    field = make_qualifier_field(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        sizes=[2, 2],
        top_n=1,
    )

    _complete_sources(party, field, admin_user)

    assert match_count(field.final.id) == 0
    qualifiers = generation_participants.get_stage_generation_participants(
        party.id, field.tournament.id, field.final.id
    ).unwrap()
    # in the order of the source stages, as before
    assert [q.id for q in qualifiers] == [
        get_ranked_participant_ids_for_stage(
            s.id, field.tournament.id
        ).unwrap()[0]
        for s in field.sources
    ]


def test_first_round_starts_after_the_sources_and_the_stage_start(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    stage_start = (datetime.utcnow() + timedelta(days=2)).replace(
        second=0, microsecond=0
    )
    field = make_qualifier_field(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        sizes=[2, 2],
        top_n=1,
        match_duration_minutes=30,
        starts_at=stage_start.isoformat(),
        **AUTOMATIC,
    )

    _complete_sources(party, field, admin_user)

    matches = [
        match
        for match in match_queries.get_matches_for_tournament(
            party.id, field.tournament.id
        )
        if match.stage_id == field.final.id
    ]
    assert matches
    assert min(m.scheduled_at for m in matches if m.scheduled_at) == (
        stage_start
    )
