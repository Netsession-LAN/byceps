Setting Up the Tournament System
================================

This page takes an existing BYCEPS installation to the point where the
first tournament can be created.


Enable the System
-----------------

Add this section to the :doc:`configuration file
</configuration_file/index>`:

.. code-block:: toml

    [tournament]
    enabled = true

See :confval:`tournament.enabled`. The setting applies to all
applications at once: it adds the tournament pages to the admin
application and to every site, and the tournament endpoints to the API
application. Restart the applications after changing it.

While the system is disabled, none of these pages and endpoints exist.
Data that was created before is kept.


Create the Database Tables
--------------------------

The tournament system brings its own database tables. On a new
installation they are created together with all others. On an existing
installation, create them with the :ref:`create-database-tables
<Create Database Tables>` command, which adds the tables that are
missing:

.. code-block:: console

    $ uv run byceps create-database-tables


Grant Permissions
-----------------

The tournament system adds these permissions:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Permission
     - Effect
   * - ``tournament.view``
     - See the tournament system in the admin application. Without it,
       the entry in the menu of a party does not appear.
   * - ``tournament.manage``
     - Create and change everything: tournaments, stages,
       participants, matches and results, categories, rule texts,
       logos, prizes and coins. On a site, users with this permission
       can write in every match chat.
   * - ``tournament.admin``
     - Makes a user selectable as a responsible admin of a tournament
       (who is then named on the tournament's public page). In the
       tournaments a user is admin of, the user acts as a referee (see
       below).

Attendees need no permission to take part or to report a result; see
:doc:`playing` for what they need instead.

The set of roles that comes with BYCEPS has two roles for the
tournament system:

``tournament_admin``
    All three permissions, for the organizers.

``tournament_referee``
    ``tournament.view`` and ``tournament.admin``, for referees.

To use the admin application at all, a user also needs
``admin.access``, for example through the role ``orga``.

To add the roles to an existing installation, import the roles again
(see :ref:`Import Authorization Roles`); roles that already exist are
skipped:

.. code-block:: console

    $ uv run byceps import-roles

Then assign the roles in the admin application. A user created with
``byceps create-superuser`` after the import has all roles already.

The permissions ``tournament.view`` and ``tournament.manage`` apply to
all tournaments of all parties.


.. _tournament-referees:

Referees
^^^^^^^^

A referee is a user with ``tournament.admin`` who has been selected in
the field :guilabel:`Admins` of a tournament. For that tournament, and
only for that one, a referee can:

- enter, correct and delete results,
- award a walkover win,
- reschedule a match and open a dispute,
- choose the host of a FlatOut 2 match,
- check participants in or revoke their check-in,
- set the status of a participant and disqualify a participant,
- write in every match chat of the tournament on the site.

Everything else, such as publishing the tournament, generating stages,
adding or removing participants, stays with ``tournament.manage``.
Users with ``tournament.manage`` can do all of the above in every
tournament without being selected.

If an existing installation still has a role with the former
permissions ``tournament.participate`` or ``tournament.report_result``,
these entries do no harm: permissions that the tournament system no
longer registers are not granted.


Run the Timers
--------------

Some tasks of the tournament system are driven by time. At present
there is one: a result that a player reported and the opponent did not
confirm within 15 minutes is handed to the admins for review.

These tasks run in a process of their own, which is started with the
command ``byceps run-tournament-timers`` (see :ref:`Run Tournament
Timers`). Keep it running next to the web applications:

.. code-block:: console

    $ uv run byceps run-tournament-timers --every 60

With ``--every``, the command stays in the foreground and runs the
tasks every given number of seconds. Without it, the tasks are run
once, which suits a cron job. The command reads the configuration file
named by the environment variable ``BYCEPS_CONFIG_FILE``.

Without the timers, the tournament system works, but unconfirmed
results stay in the state "Awaiting confirmation" until an admin deals
with them.

With Docker Compose
^^^^^^^^^^^^^^^^^^^

The :doc:`Docker Compose setup </installation_docker/index>` contains
the timers as the service ``byceps-tournament-timers``. It belongs to
the profile ``tournament`` and is therefore only started on request:

.. code-block:: console

    $ docker compose --profile tournament up


Find the Pages
--------------

In the admin application
    Open a party, then :guilabel:`More`, then :guilabel:`Tournament
    system`. Tournaments always belong to a party.

On a site
    The tournament pages start at ``/tournaments/``. The site has to
    be assigned to a party; the tournaments of that party are shown.
    To make the pages easy to find, add a link to ``/tournaments/`` to
    the navigation of the site.

    At their top, the tournament pages show three links of their own:
    :guilabel:`Tournaments`, :guilabel:`Timetable` and :guilabel:`Open
    matches`. A submenu that the site navigation defines for the
    tournament pages replaces them.

In the API
    See :doc:`reference`.


Uploaded Images
---------------

Logos of tournaments, sponsors and teams are stored below the data
directory of BYCEPS, in :file:`parties/{party ID}/tournament/`, and are
requested by browsers at ``/data/parties/…``. The web server in front of
BYCEPS has to serve the data directory at ``/data/``, which the nginx
configuration that comes with BYCEPS does.

Uploads are accepted as JPEG, PNG or WEBP. They are subject to the
size limit BYCEPS has for request bodies in general.


Languages
---------

The pages of the tournament system are available in English and
German, like the rest of BYCEPS.
