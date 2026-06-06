import os

from app.models import DecisionSnapshot, SimulatedPosition


class InMemoryDecisionStore:
    def __init__(self) -> None:
        self._snapshots: list[DecisionSnapshot] = []
        self._positions: list[SimulatedPosition] = []

    def next_snapshot_id(self) -> int:
        return len(self._snapshots) + 1

    def next_position_id(self) -> int:
        return len(self._positions) + 1

    def append_snapshot(self, snapshot: DecisionSnapshot) -> None:
        self._snapshots.append(snapshot.model_copy(deep=True))

    def append_position(self, position: SimulatedPosition) -> None:
        self._positions.append(position.model_copy(deep=True))

    def list_snapshots(self) -> list[DecisionSnapshot]:
        return [snapshot.model_copy(deep=True) for snapshot in self._snapshots]

    def list_positions(self) -> list[SimulatedPosition]:
        return [position.model_copy(deep=True) for position in self._positions]


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", "postgresql:///ai_futures_robot")
