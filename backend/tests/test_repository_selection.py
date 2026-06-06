from app.models import DecisionSnapshotCreate
from app.repositories import InMemoryDecisionRepository, PostgresDecisionRepository


class FakeCursor:
    def __init__(self, fetchone_result=(1,), fetchall_result=None):
        self.fetchone_result = fetchone_result
        self.fetchall_result = fetchall_result or []
        self.executed = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))

    def fetchone(self):
        return self.fetchone_result

    def fetchall(self):
        return self.fetchall_result

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class FakeConnection:
    def __init__(self, cursor):
        self._cursor = cursor
        self.commits = 0

    def cursor(self):
        return self._cursor

    def commit(self):
        self.commits += 1

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_in_memory_repository_still_persists_snapshot():
    repository = InMemoryDecisionRepository()
    snapshot = repository.create_snapshot(
        DecisionSnapshotCreate(
            coin="BTC",
            timeframe="15m",
            direction="继续观察",
            confidence=56,
            bull_summary="多头理由有限",
            bear_summary="空头理由一般",
            adjudicator_summary="先观察",
            signal_direction="观望",
            signal_price=61118.6,
            entry_low=None,
            entry_high=None,
            stop_loss=None,
            target_price=None,
        )
    )

    assert snapshot.id == 1
    assert repository.list_snapshots()[0].payload.coin == "BTC"


def test_postgres_repository_uses_insert_and_returns_snapshot():
    cursor = FakeCursor(fetchone_result=(7,))
    connection = FakeConnection(cursor)
    repository = PostgresDecisionRepository("postgresql:///fake", connect_fn=lambda _: connection)

    snapshot = repository.create_snapshot(
        DecisionSnapshotCreate(
            coin="BTC",
            timeframe="15m",
            direction="建议手动下单",
            confidence=70,
            bull_summary="多头观点",
            bear_summary="空头观点",
            adjudicator_summary="裁决观点",
            signal_direction="偏多",
            signal_price=61118.6,
            entry_low=60980.0,
            entry_high=61150.0,
            stop_loss=60720.0,
            target_price=61580.0,
        )
    )

    assert snapshot.id == 7
    assert connection.commits >= 1
    assert any("INSERT INTO decision_snapshots" in sql for sql, _ in cursor.executed)
