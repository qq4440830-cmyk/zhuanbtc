from collections.abc import Callable
from datetime import datetime

from app.db import InMemoryDecisionStore
from app.models import (
    DecisionSnapshot,
    DecisionSnapshotCreate,
    SimulatedPosition,
    SimulatedPositionCreate,
)

try:
    import psycopg
except ImportError:  # pragma: no cover - optional at import time
    psycopg = None


class InMemoryDecisionRepository:
    def __init__(self, store: InMemoryDecisionStore | None = None) -> None:
        if store is None:
            store = InMemoryDecisionStore()
        self.store = store

    def create_snapshot(self, payload: DecisionSnapshotCreate) -> DecisionSnapshot:
        snapshot = DecisionSnapshot(
            id=self.store.next_snapshot_id(),
            payload=DecisionSnapshotCreate(**payload.model_dump()),
            created_at=datetime.now().isoformat(),
        )
        self.store.append_snapshot(snapshot)
        return snapshot.model_copy(deep=True)

    def create_position(self, payload: SimulatedPositionCreate) -> SimulatedPosition:
        position = SimulatedPosition(
            id=self.store.next_position_id(),
            payload=SimulatedPositionCreate(**payload.model_dump()),
        )
        self.store.append_position(position)
        return position.model_copy(deep=True)

    def list_snapshots(self) -> list[DecisionSnapshot]:
        return self.store.list_snapshots()

    def list_positions(self) -> list[SimulatedPosition]:
        return self.store.list_positions()

    def get_snapshot(self, snapshot_id: int) -> DecisionSnapshot | None:
        for snapshot in self.store.list_snapshots():
            if snapshot.id == snapshot_id:
                return snapshot
        return None


class PostgresDecisionRepository:
    def __init__(self, database_url: str, connect_fn: Callable | None = None) -> None:
        self.database_url = database_url
        self._connect_fn = connect_fn or psycopg.connect
        if self._connect_fn is None:
            raise RuntimeError("psycopg is not installed")
        self._ensure_schema()

    def create_snapshot(self, payload: DecisionSnapshotCreate) -> DecisionSnapshot:
        with self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO decision_snapshots (
                    profile_id, coin, timeframe, direction, confidence, bull_summary, bear_summary, adjudicator_summary,
                    signal_direction, signal_price, entry_low, entry_high, stop_loss, target_price
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    payload.profile_id,
                    payload.coin,
                    payload.timeframe,
                    payload.direction,
                    payload.confidence,
                    payload.bull_summary,
                    payload.bear_summary,
                    payload.adjudicator_summary,
                    payload.signal_direction,
                    payload.signal_price,
                    payload.entry_low,
                    payload.entry_high,
                    payload.stop_loss,
                    payload.target_price,
                ),
            )
            snapshot_id = cursor.fetchone()[0]
            connection.commit()
        return DecisionSnapshot(id=snapshot_id, payload=DecisionSnapshotCreate(**payload.model_dump()))

    def create_position(self, payload: SimulatedPositionCreate) -> SimulatedPosition:
        with self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO simulated_positions (
                    snapshot_id, coin, profile_id, side, capital, leverage, entry_price, stop_loss, take_profit
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    payload.snapshot_id,
                    payload.coin,
                    payload.profile_id,
                    payload.side,
                    payload.capital,
                    payload.leverage,
                    payload.entry_price,
                    payload.stop_loss,
                    payload.take_profit,
                ),
            )
            position_id = cursor.fetchone()[0]
            connection.commit()
        return SimulatedPosition(id=position_id, payload=SimulatedPositionCreate(**payload.model_dump()))

    def list_snapshots(self) -> list[DecisionSnapshot]:
        with self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, coin, timeframe, direction, confidence, bull_summary, bear_summary, adjudicator_summary
                    , signal_direction, signal_price, entry_low, entry_high, stop_loss, target_price, created_at, profile_id
                FROM decision_snapshots
                ORDER BY id DESC
                """
            )
            rows = cursor.fetchall()

        return [
            DecisionSnapshot(
                id=row[0],
                payload=DecisionSnapshotCreate(
                    profile_id=row[15] or "rui",
                    coin=row[1],
                    timeframe=row[2],
                    direction=row[3],
                    confidence=row[4],
                    bull_summary=row[5],
                    bear_summary=row[6],
                    adjudicator_summary=row[7],
                    signal_direction=row[8],
                    signal_price=row[9],
                    entry_low=row[10],
                    entry_high=row[11],
                    stop_loss=row[12],
                    target_price=row[13],
                ),
                created_at=row[14].isoformat() if row[14] else None,
            )
            for row in rows
        ]

    def list_positions(self) -> list[SimulatedPosition]:
        with self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, snapshot_id, coin, profile_id, side, capital, leverage, entry_price, stop_loss, take_profit
                FROM simulated_positions
                ORDER BY id DESC
                """
            )
            rows = cursor.fetchall()

        return [
            SimulatedPosition(
                id=row[0],
                payload=SimulatedPositionCreate(
                    snapshot_id=row[1],
                    coin=row[2],
                    profile_id=row[3],
                    side=row[4],
                    capital=row[5],
                    leverage=row[6],
                    entry_price=row[7],
                    stop_loss=row[8],
                    take_profit=row[9],
                ),
            )
            for row in rows
        ]

    def get_snapshot(self, snapshot_id: int) -> DecisionSnapshot | None:
        with self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, coin, timeframe, direction, confidence, bull_summary, bear_summary, adjudicator_summary,
                       signal_direction, signal_price, entry_low, entry_high, stop_loss, target_price, created_at, profile_id
                FROM decision_snapshots
                WHERE id = %s
                """,
                (snapshot_id,),
            )
            row = cursor.fetchone()

        if not row:
            return None

        return DecisionSnapshot(
            id=row[0],
            payload=DecisionSnapshotCreate(
                profile_id=row[15] or "rui",
                coin=row[1],
                timeframe=row[2],
                direction=row[3],
                confidence=row[4],
                bull_summary=row[5],
                bear_summary=row[6],
                adjudicator_summary=row[7],
                signal_direction=row[8],
                signal_price=row[9],
                entry_low=row[10],
                entry_high=row[11],
                stop_loss=row[12],
                target_price=row[13],
            ),
            created_at=row[14].isoformat() if row[14] else None,
        )

    def _ensure_schema(self) -> None:
        with self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS decision_snapshots (
                    id BIGSERIAL PRIMARY KEY,
                    profile_id TEXT NOT NULL DEFAULT 'rui',
                    coin TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    confidence INTEGER NOT NULL,
                    bull_summary TEXT NOT NULL,
                    bear_summary TEXT NOT NULL,
                    adjudicator_summary TEXT NOT NULL,
                    signal_direction TEXT NOT NULL DEFAULT '观望',
                    signal_price DOUBLE PRECISION NOT NULL DEFAULT 0,
                    entry_low DOUBLE PRECISION,
                    entry_high DOUBLE PRECISION,
                    stop_loss DOUBLE PRECISION,
                    target_price DOUBLE PRECISION,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            cursor.execute(
                "ALTER TABLE decision_snapshots ADD COLUMN IF NOT EXISTS signal_direction TEXT NOT NULL DEFAULT '观望'"
            )
            cursor.execute("ALTER TABLE decision_snapshots ADD COLUMN IF NOT EXISTS profile_id TEXT NOT NULL DEFAULT 'rui'")
            cursor.execute(
                "ALTER TABLE decision_snapshots ADD COLUMN IF NOT EXISTS signal_price DOUBLE PRECISION NOT NULL DEFAULT 0"
            )
            cursor.execute("ALTER TABLE decision_snapshots ADD COLUMN IF NOT EXISTS entry_low DOUBLE PRECISION")
            cursor.execute("ALTER TABLE decision_snapshots ADD COLUMN IF NOT EXISTS entry_high DOUBLE PRECISION")
            cursor.execute("ALTER TABLE decision_snapshots ADD COLUMN IF NOT EXISTS stop_loss DOUBLE PRECISION")
            cursor.execute("ALTER TABLE decision_snapshots ADD COLUMN IF NOT EXISTS target_price DOUBLE PRECISION")
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS simulated_positions (
                    id BIGSERIAL PRIMARY KEY,
                    snapshot_id BIGINT NOT NULL,
                    coin TEXT NOT NULL,
                    profile_id TEXT NOT NULL DEFAULT 'rui',
                    side TEXT NOT NULL,
                    capital DOUBLE PRECISION NOT NULL,
                    leverage INTEGER NOT NULL,
                    entry_price DOUBLE PRECISION NOT NULL,
                    stop_loss DOUBLE PRECISION NOT NULL,
                    take_profit DOUBLE PRECISION NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            cursor.execute("ALTER TABLE simulated_positions ADD COLUMN IF NOT EXISTS profile_id TEXT NOT NULL DEFAULT 'rui'")
            connection.commit()

    def _connect(self):
        return self._connect_fn(self.database_url)
