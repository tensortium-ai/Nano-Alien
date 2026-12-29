from contextlib import contextmanager
from datetime import datetime, timezone

import pytest

from app.services.request_limits import RequestLimitExceeded, consume_request_budget


class Cursor:
    def __init__(self, connection):
        self.connection = connection
        self.result = (1,)

    def execute(self, query, params):
        self.connection.calls.append((query, params))
        if self.connection.exceeded:
            self.result = None

    def fetchone(self):
        result, self.result = self.result, None
        return result


class Connection:
    def __init__(self, exceeded=False):
        self.exceeded = exceeded
        self.calls = []
        self.committed = False
        self.rolled_back = False

    @contextmanager
    def transaction(self):
        try:
            yield
            self.committed = True
        except Exception:
            self.rolled_back = True
            raise

    @contextmanager
    def cursor(self):
        yield Cursor(self)


def test_budget_uses_hmac_identity_and_atomic_upsert(monkeypatch):
    monkeypatch.setenv("NANO_ALIEN_RATE_LIMIT_SECRET", "s" * 48)
    connection = Connection()
    now = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)

    consume_request_budget(
        connection, client_address="192.0.2.10", route="challenge",
        limit=10, window_seconds=900, now=now,
    )

    query, params = connection.calls[0]
    assert "ON CONFLICT" in query
    assert "request_count < %s" in query
    assert "192.0.2.10" not in str(params)
    assert params[0] != "192.0.2.10"
    assert params[1] == datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
    assert params[2] == 10
    assert connection.committed


def test_budget_rejects_excess_and_rolls_back(monkeypatch):
    monkeypatch.setenv("NANO_ALIEN_RATE_LIMIT_SECRET", "s" * 48)
    connection = Connection(exceeded=True)
    with pytest.raises(RequestLimitExceeded):
        consume_request_budget(
            connection, client_address="192.0.2.10", route="complete",
            limit=20, window_seconds=900,
        )
    assert connection.rolled_back
    assert not connection.committed


def test_budget_fails_closed_without_hmac_secret(monkeypatch):
    monkeypatch.delenv("NANO_ALIEN_RATE_LIMIT_SECRET", raising=False)
    with pytest.raises(RuntimeError, match="RATE_LIMIT_SECRET"):
        consume_request_budget(
            Connection(), client_address="192.0.2.10", route="challenge",
            limit=10, window_seconds=900,
        )


def test_budget_requires_aware_clock(monkeypatch):
    monkeypatch.setenv("NANO_ALIEN_RATE_LIMIT_SECRET", "s" * 48)
    with pytest.raises(ValueError, match="timezone-aware"):
        consume_request_budget(
            Connection(), client_address="192.0.2.10", route="challenge",
            limit=10, window_seconds=900, now=datetime(2026, 1, 1),
        )
