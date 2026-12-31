Tournament test matrix
======================

The matrix proves the tournament system against its documentation
(``docs/features/tournament/``): every combination of mode, stage
structure and participant count runs through a whole lifecycle, and
tables of target outcomes pin down what each action does in each
situation and for each role.


What runs when
--------------

A normal test run (without ``-m``) takes only the inventory test of
the matrix (``test_inventory.py``). Everything else is behind a marker:

``tournament_matrix``
    Layers A and B, the state tables (situation, match, participant,
    stage, party, pages), the permission tables, the concurrent pairs,
    the form rules, the time checks, the pairs of stages built by hand
    and the validity of the combinations. A matrix test without a
    marker of its own gets this one when it is collected.

``tournament_matrix_short``
    The short version of layer A (2^n and 2^n+1 participants), a part
    of ``tournament_matrix``. It runs with that marker, or alone with
    ``-m tournament_matrix_short``.

``tournament_matrix_nightly``
    Layer C (triples of switch values).

``tournament_completeness``
    The completeness proofs of a recorded run.

``tournament_crossing``, ``tournament_cross_check``
    The crossing of the state tables with all stage types, and the full
    cross product.

Run a part in several processes, each with a database of its own, with
``TOURNAMENT_MATRIX_SHARD=<index>/<count>``, for example::

    TOURNAMENT_MATRIX_SHARD=3/24 pytest -m tournament_matrix \
        tests/integration/services/tournament/matrix

All invariants of a lifecycle case stay in the same part. Other tests
of the tournament system are split by module, a module named
``*_matrix.py`` (a matrix of long tests of its own) by test.


Inventory
---------

``inventory_core.json`` lists the routes, forms, settings, audit
actions, signals and enums of the core. ``test_inventory.py`` fails
when the code has something the file does not list, or the other way
round, so a new route or action does not go untested. Every extension
package (a subpackage of ``byceps/services/tournament`` with an
``extension.py``) gets a scope of its own; the tests of an extension
cover it, the core inventory does not. Renew the file after a deliberate
change::

    TOURNAMENT_INVENTORY_RENEW=1 pytest \
        tests/integration/services/tournament/matrix/test_inventory.py


Tables of target outcomes
-------------------------

The ``state_*.csv`` and ``permission_*.csv`` files hold one row per
cell: the action, the variant, the situation or role, the expected
outcome (``allowed`` with its effect, ``forbidden`` with an error key
``err:…``, or a status code) and the passage of the documentation it
rests on. Error keys map to the messages in ``state_known_*.py``, named by
their message IDs in the code; a message counts in any language of the
catalogs. The state tables are maintained in the CSV files themselves.

The permission tables follow from the routes; write them anew with::

    python -m tests.integration.services.tournament.matrix.permission_targets

A cell that does not meet its target fails. A deviation that is known
and not yet fixed is listed with its reason in the known lists
(``known_failures.py``, ``crossing_known_*.py``, ``state_known_*.py``,
``permission_known.py``) and is removed from there once it is fixed.


Overview
--------

``matrix_overview.md`` lists every combination with its verdict and the
number of cases per layer. Write it anew after a change to the formats
or the pair rules::

    python -m tests.integration.services.tournament.matrix.overview \
        tests/integration/services/tournament/matrix/matrix_overview.md
