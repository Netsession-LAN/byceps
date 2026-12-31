Tournament System
=================

The tournament system runs the tournaments of a LAN party inside
BYCEPS: attendees register on the party site with the account and
ticket they already have, brackets are generated and kept up to date,
players report their results themselves, and the organizers keep an
overview in the admin application.

.. figure:: tournament/site_bracket.png
   :alt: The bracket page of a double elimination tournament with
         winner bracket and loser bracket

   The bracket of a running double elimination tournament on the party
   site


What It Offers
--------------

For attendees, on the party site:

- a list of the party's tournaments, a timetable and a list of the
  matches that are currently open
- registration alone or as a team, with an invite code for team mates
- a check-in before the tournament starts
- brackets, group tables, match overviews and rankings
- a page for every match where the players report the result, the
  opponent confirms it, and both can chat with the admins

For organizers, in the admin application:

- a short page that creates a tournament, and its settings in sections
- nine formats: single and double elimination, groups, league, Swiss
  and three free-for-all formats
- templates that set up the stages at once, for example a preliminary
  round and a main stage that fit the number of participants
- a tab per step: structure, participants, seeding and drawing,
  matches, final standings and prizes
- drawn matches with seeding and a timetable
- result entry, corrections, walkovers and disputes
- prizes, rule texts, logos and sponsors
- optionally *coins*, a currency per party that limits how many
  tournaments an attendee can enter

For integrations:

- a read-only JSON API with tournaments, brackets, results and
  standings
- metrics for Prometheus
- signals that other code can subscribe to

And to keep everybody up to date: :doc:`notifications
<tournament/notifications>` in the browser and on Discord.

The tournament system is optional and turned off by default.


In Short
--------

#. Enable the system in the configuration file and create its database
   tables: :doc:`tournament/setup`.

#. In the admin application, create a category, then a tournament, and
   add its stages: :doc:`tournament/organizing` and
   :doc:`tournament/formats`.

#. Attendees register on the party site at ``/tournaments/``:
   :doc:`tournament/playing`.

#. Put the tournament live, generate the matches and let the players
   report their results.

:doc:`tournament/reference` describes the API, the metrics and the
signals.


.. toctree::
   :maxdepth: 2
   :hidden:

   tournament/setup
   tournament/organizing
   tournament/formats
   tournament/divisions
   tournament/ticket_entries
   tournament/late_registration
   tournament/playing
   tournament/reference
   tournament/notifications
