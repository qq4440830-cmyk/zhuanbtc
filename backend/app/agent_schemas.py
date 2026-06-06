from pydantic import BaseModel


class RoleDecision(BaseModel):
    role: str
    summary: str
    confidence: int
    evidence_points: list[str]
    action: str | None = None
