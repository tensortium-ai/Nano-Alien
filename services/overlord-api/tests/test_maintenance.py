from contextlib import contextmanager
from datetime import datetime, timezone

import pytest

from app.maintenance import prune_request_buckets


class Cursor:
    def __init__(self, deleted):
        self.deleted = deleted

    def fetchall(self):
        return [(1,) for _ in range(self.deleted)]


class Connection:
    def __init__(self, batches):
        self.batches = list(batches)
        self.calls = []
        self.transactions = 0

    @contextmanager
    def transaction(self):
        self.transactions += 1
        yield

    def execute(self, query, params):
        self.calls.append((query, params))
        return Cursor(self.batches.pop(0))


def test_prune_request_buckets_deletes_in_bounded_batches():
    connection = Connection([2, 2, 1])
    now = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)

    deleted = prune_request_buckets(
        connection, retention_hours=24, batch_size=2, now=now
    )

    assert deleted == 5
    assert len(connection.calls) == 3
    assert connection.transactions == 3
    assert all("SKIP LOCKED" in query for query, _ in connection.calls)
    assert all(params[0] == datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc) for _, params in connection.calls)
    assert all(params[1] == 2 for _, params in connection.calls)


def test_prune_request_buckets_returns_when_no_rows_are_expired():
    connection = Connection([0])

    assert prune_request_buckets(connection) == 0
    assert len(connection.calls) == 1


@pytest.mark.parametrize("retention", [0, -1, 8761])
def test_prune_rejects_invalid_retention(retention):
    with pytest.raises(ValueError, match="retention_hours"):
        prune_request_buckets(Connection([]), retention_hours=retention)


@pytest.mark.parametrize("batch_size", [0, -1, 50001])
def test_prune_rejects_invalid_batch_size(batch_size):
    with pytest.raises(ValueError, match="batch_size"):
        prune_request_buckets(Connection([]), batch_size=batch_size)


def test_prune_requires_timezone_aware_clock():
    with pytest.raises(ValueError, match="timezone-aware"):
        prune_request_buckets(
            Connection([]), now=datetime(2026, 12, 29, 12, 0)
        )
