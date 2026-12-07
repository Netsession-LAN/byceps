API, Metrics and Signals
========================

This page is for people who connect other software to the tournament
system: a stream overlay or info screen that shows brackets, a
monitoring system, or their own additions to BYCEPS.


API
---

The API application offers three read-only endpoints. They exist only
while the tournament system is enabled.

.. list-table::
   :header-rows: 1
   :widths: 55 45

   * - Request
     - Returns
   * - ``GET /v1/tournaments/tournaments``
     - the tournaments of a party
   * - ``GET /v1/tournaments/tournaments/<tournament ID>``
     - one tournament with its stages, participants and matches
   * - ``GET /v1/tournaments/tournaments/<tournament ID>/standings``
     - the ranking of a tournament with the prizes

Common to all three:

Authentication
    Requests need an API token, sent as ``Authorization: Bearer
    <token>``. API tokens are created in the admin application. A
    request without a valid token is answered with status ``401``.

Party
    The query parameter ``party_id`` is required. Without it the
    answer is ``400``, for an unknown party ``404``.

Visibility
    Only tournaments that are visible on the website are returned.
    Others are treated as unknown (``404``).

Caching
    Responses carry an ``ETag`` header. A request that sends the value
    back in ``If-None-Match`` gets ``304 Not Modified`` if nothing has
    changed, which makes frequent polling cheap.

Times are given in ISO 8601 format in UTC.

.. code-block:: console

    $ curl -H "Authorization: Bearer $TOKEN" \
        "https://api.example/v1/tournaments/tournaments?party_id=lan-2026&status=live"

List of tournaments
^^^^^^^^^^^^^^^^^^^

Optional query parameters filter the list: ``status`` (``draft``,
``live``, ``closed``, ``canceled``), ``mode`` (``duel``, ``ffa``) and
``game`` (the exact name of the game). Unknown values of ``status``
and ``mode`` are ignored.

The response is a list of objects like this one:

.. code-block:: json

    {
      "id": "01a25121-e523-7379-bad9-9c41eba98b70",
      "party_id": "lan-2026",
      "category_id": "01a25121-e503-7759-864c-ec233137580d",
      "slug": "rocket-arena-1v1",
      "title": "Rocket Arena 1v1",
      "subtitle": "Double elimination, best aim wins",
      "game": "Rocket Arena",
      "mode": "duel",
      "status": "live",
      "phase": "running",
      "starts_at": "2026-12-11T18:00:00+00:00",
      "registration_open": true
    }

``phase`` restates the status in general terms: ``planned`` (draft),
``running`` (live), ``completed`` (closed) or ``canceled``.
``registration_open`` is the setting of the tournament; attendees can
actually register only while the status is ``draft`` as well.

A single tournament
^^^^^^^^^^^^^^^^^^^

The response is an object with four keys:

``tournament``
    The tournament, as in the list.

``stages``
    The stages in their order, each with ``id``, ``order_no``,
    ``type``, ``name``, ``status`` (``draft``, ``live``, ``closed``),
    ``phase``, ``advance_count`` (how many participants qualify, if
    set), ``rounds_total`` (for Swiss stages), ``settings`` and
    ``groups``.

    For stages with round robin groups, league and Swiss stages,
    ``groups`` contains the tables: a list of groups with ``name`` and
    ``standings``. The ``name`` of a group is ``Group A``, ``Group B``
    and so on, or ``null`` if the stage has a single table. A row of
    the standings has ``rank``,
    ``participant_id``, ``name``, ``logo_url``, ``played``, ``wins``,
    ``draws``, ``losses``, ``points``, ``score_for``,
    ``score_against``, ``diff``, ``tiebreak`` and ``status``
    (``qualified``, ``eliminated`` or ``null``). ``draws`` is always
    ``0``, as there are no draws. ``tiebreak`` is an object that holds
    ``buchholz`` for Swiss stages and is empty otherwise. For other
    stages, ``groups`` is ``null``.

``participants``
    The participants, each with ``id``, ``name``, ``type`` (``user``
    or ``team``), ``logo_url``, ``seed``, ``status`` and
    ``checkin_state``.

``matches``
    The matches of all stages. A match looks like this:

    .. code-block:: json

        {
          "id": "01a25121-e5e7-7323-bed1-a42b48776b19",
          "stage_id": "01a25121-e53c-74ae-bbc7-ed191e1def32",
          "round_no": 1,
          "match_no": 1,
          "round_label": "WB #1",
          "bracket": "upper",
          "reset": null,
          "skipped": false,
          "state": "completed",
          "scheduled_at": "2026-12-11T18:00:00+00:00",
          "next_match_id": "01a25121-e5e7-7323-bed1-a42fd2324835",
          "loser_next_match_id": "01a25121-e5e7-7323-bed1-a4320415f76b",
          "settings": {},
          "slots": [
            {
              "slot_no": 1,
              "participant_id": "01a25121-e552-7643-9316-c8058db08eef",
              "name": "Ada",
              "logo_url": null,
              "bye": false,
              "withdrawn": false,
              "source": null,
              "placement": null,
              "points": null,
              "advances": null
            },
            {
              "slot_no": 2,
              "participant_id": "01a25121-e56e-7034-adff-fc292eb6ea0f",
              "name": "Cinder",
              "logo_url": null,
              "bye": false,
              "withdrawn": false,
              "source": null,
              "placement": null,
              "points": null,
              "advances": null
            }
          ],
          "result": {
            "winner_slot": 1,
            "confirmed": true,
            "walkover": false,
            "score_display": "2:0",
            "scores": {"1": 2, "2": 0},
            "placements": {},
            "score": {"display": "2:0", "slots": {"1": 2, "2": 0}},
            "ranking": {}
          }
        }

    ``state`` is one of ``pending``, ``ready``, ``in_progress``,
    ``pending_confirmation``, ``needs_admin_review``, ``disputed`` and
    ``completed`` (``in_progress`` is defined, but not set by the
    tournament system at present). ``bracket`` is ``upper``, ``lower`` or
    ``grand_final`` in double elimination stages and ``null``
    otherwise. ``next_match_id`` and ``loser_next_match_id`` name the
    matches the winner and the loser move on to, which is enough to
    draw a bracket. ``source`` of a slot is ``null`` or, if the slot
    is filled from an earlier match, an object with ``match_id`` and
    ``outcome`` (``winner`` or ``loser``). ``result`` is ``null`` as
    long as there is no result. ``score_display`` is the score as text;
    for a walkover (``walkover`` is ``true``), it is ``walkover``.

Standings
^^^^^^^^^

The response is an object with ``tournament_id``, ``final`` (whether
the ranking is final), ``has_results`` and ``standings``. A row
of the standings has ``rank``, ``rank_from`` and ``rank_to`` (the
range of places, for participants who share a place),
``participant_id``, ``name``, ``logo_url`` and ``prize``: the prize for
the place, or ``null``. A prize has ``title`` (the first line of its
text, without markup), ``sponsor`` (always ``null`` at present),
``body`` and ``body_format``.


.. _tournament-visibility:

Visibility
----------

What the tournament system shows to whom:

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - Content
     - Visible to
   * - tournaments, brackets, matches, results, ranking, schedule,
       teams with their members and seats, players, the tournament
       admins
     - everybody, also without being logged in, as long as the
       tournament is visible on the website
   * - the history of a match (the events, their time and the user
       who caused them)
     - everybody, like the match page itself
   * - the messages of a match chat
     - logged-in users only; they are not even loaded for visitors
       who are not logged in
   * - the invite code of a team
     - the users who manage the team
   * - the API
     - clients with an API token

Writing in a match chat is reserved for the participants of the match
(solo players, or all members of the teams, not only the captains) and
for the referees of the tournament (see :ref:`tournament-referees`),
which includes users with the permission ``tournament.manage``. The
site refuses messages of other users.

What stays public should be covered by the privacy policy of the site.


Metrics
-------

If the tournament system and the metrics endpoint of the admin
application (see :confval:`metrics.enabled`) are both enabled, the
endpoint also contains these metrics:

.. list-table::
   :header-rows: 1
   :widths: 48 52

   * - Metric
     - Meaning
   * - ``tournament_count{party}``
     - Number of tournaments of the party
   * - ``tournament_participant_count{party}``
     - Number of participants, including those who withdrew
   * - ``tournament_match_count{party, state}``
     - Number of matches per state
   * - ``tournament_failed_result_report_count{party}``
     - Number of matches that are waiting for an admin (under review
       or disputed)
   * - ``tournament_api_error_rate_percent{endpoint}``
     - Share of API requests that failed with a server error, over the
       last five minutes. Requests answered with a client error (4xx)
       are not counted at all.
   * - ``tournament_api_latency_p95_ms{endpoint}``
     - 95th percentile of the response time of the API in
       milliseconds, over the last five minutes

The label ``endpoint`` is the name of the view, not the path of the
address.

``tournament_failed_result_report_count`` is the one to watch during a
party. If it stays above zero, players are waiting for a decision.


Signals
-------

The tournament system emits :doc:`signals </concepts/signals>` that
other code in the same application can subscribe to. They are defined
in ``byceps.services.tournament.signals``.

.. list-table::
   :header-rows: 1
   :widths: 38 62

   * - Signal
     - Emitted when
   * - ``tournament_published``
     - a tournament goes live
   * - ``tournament_published_committed``
     - a tournament has gone live and the change is stored
   * - ``tournament_updated_committed``
     - the settings of a tournament were changed and stored
   * - ``tournament_closed``
     - a tournament is completed
   * - ``tournament_canceled``
     - a tournament is canceled
   * - ``tournament_deleting``
     - a tournament is about to be deleted
   * - ``stage_started``
     - a stage of a live tournament went live because its matches
       were generated (not sent for stages that go live when the
       tournament does)
   * - ``participant_registered``
     - a player registered for a tournament alone
   * - ``participant_disqualified``
     - an admin disqualified or removed a participant
   * - ``match_ready``
     - a match of a live tournament became ready to play
   * - ``flatout2_match_host_assigned``
     - a new host was set for a FlatOut 2 match that is ready to play
       in a live tournament
   * - ``match_result_reported``
     - a result was reported and accepted
   * - ``match_completed``
     - a reported result completed a match (not sent for byes and for
       a second grand final that is skipped)
   * - ``match_chat_message_posted``
     - a message was written in a match chat
   * - ``match_rescheduled``
     - an admin moved a match to another time
   * - ``match_disputed``
     - an admin opened a dispute for a match

Unless its name ends in ``_committed``, a signal is sent while the
change is being made, before it is stored in the database. A receiver
that wants to do something that cannot be taken back, such as sending
a message, should therefore only note what is to be done and do it
afterwards.

No signal is sent when a team is created or joined, or when an
unconfirmed result is handed to the admins after 15 minutes.


Extensions
----------

Additions to the tournament system can be packaged as an *extension*:
a module that is named in the list ``EXTENSION_MODULE_NAMES`` in
``byceps.services.tournament.extensions``. An extension is activated
by adding its module name to that list.

An extension module can provide any of these functions:

``register_admin(blueprint)``
    Called when the admin pages of the tournament system are set up.
    The extension can add routes to the blueprint, a navigation entry,
    tabs to the page of a tournament and fields to the wizard that
    creates tournaments.

``register_site(blueprint)``
    Called when the site pages are set up. The extension can add
    routes and content to the list of tournaments.

``get_timer_tasks()``
    Returns tasks that the :ref:`timers <Run Tournament Timers>` run
    along with their own.

The functions that add to the pages are in
``byceps.services.tournament.blueprints.extension_points``. An
extension usually also subscribes to the signals above.
