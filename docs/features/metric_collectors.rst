Metric Collectors
=================

BYCEPS can expose metrics for Prometheus_ at ``/metrics/`` on the admin
application (see :confval:`metrics.enabled`): numbers of users, tickets,
orders, seats and more.

Code that adds to BYCEPS, for example a new service with its own
blueprint, can contribute its own metrics to that endpoint by
registering a *metric collector*. The metrics service calls the
registered collectors, so it does not need to know (or import) the
code that provides them.

.. _Prometheus: https://prometheus.io/


Writing a Collector
-------------------

A collector is a callable without arguments that returns ``Metric``
objects. It is called in an application context each time the metrics
endpoint is requested, after the built-in metrics have been collected.

.. code-block:: python

    from collections.abc import Iterator

    from byceps.services.metrics.models import Label, Metric


    def collect_metrics() -> Iterator[Metric]:
        yield Metric('raffle_ticket_count', 42)

        for party_id, count in [('lan-2026', 7)]:
            yield Metric(
                'raffle_winner_count',
                count,
                labels=[Label('party', party_id)],
            )

A ``Metric`` has a name, a numeric value and an optional list of
labels; a ``Label`` has a name and a value. The example above results
in these lines in the output of the endpoint:

.. code-block:: none

    raffle_ticket_count 42
    raffle_winner_count{party="lan-2026"} 7

The name is emitted as given. Choose names that cannot collide with
those of the built-in metrics, for example with a common prefix.


Registering a Collector
-----------------------

Register the collector with the application the metrics endpoint
belongs to, which is the admin application:

.. code-block:: python

    from byceps.services.metrics.metrics_service import (
        register_metric_collector,
    )

    register_metric_collector(app, collect_metrics)

A blueprint can do that at the moment it is registered with the
application:

.. code-block:: python

    blueprint.record_once(
        lambda state: register_metric_collector(state.app, collect_metrics)
    )

Collectors are kept per application and are called in the order they
were registered.


Failing Collectors
------------------

If a collector raises a database error (an ``SQLAlchemyError``), a
warning with the event ``metric_collector_failed`` is logged and the
metrics of that collector are left out of the response. The built-in
metrics and those of the other collectors are still delivered, so one
broken contribution does not take down the whole endpoint.

Metrics the collector yielded before the error are part of the
response. Other exceptions are not caught.
