"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask import Flask
from sqlalchemy.exc import OperationalError

from byceps.services.metrics import metrics_service
from byceps.services.metrics.models import Metric


def test_registered_collectors_are_collected():
    app = Flask(__name__)
    metrics_service.register_metric_collector(
        app, lambda: iter([Metric('extra_count', 3)])
    )
    metrics_service.register_metric_collector(
        app, lambda: iter([Metric('other_count', 5)])
    )

    with app.app_context():
        metrics = list(metrics_service._collect_registered_metrics())

    assert metrics == [Metric('extra_count', 3), Metric('other_count', 5)]


class _FailingCollector:
    """Fails like a collector whose database query breaks."""

    def __iter__(self):
        return self

    def __next__(self):
        raise OperationalError('SELECT 1', {}, Exception('database gone'))


def test_failing_collector_is_skipped():
    failing_collector = _FailingCollector

    app = Flask(__name__)
    metrics_service.register_metric_collector(app, failing_collector)
    metrics_service.register_metric_collector(
        app, lambda: iter([Metric('extra_count', 3)])
    )

    with app.app_context():
        metrics = list(metrics_service._collect_registered_metrics())

    assert metrics == [Metric('extra_count', 3)]


def test_without_app_context_nothing_is_collected():
    assert list(metrics_service._collect_registered_metrics()) == []
