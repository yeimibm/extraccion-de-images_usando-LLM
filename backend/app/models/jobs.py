from datetime import datetime, timezone
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field

from app.models.contracts import AnalysisResponse


class JobStage(StrEnum):
    UPLOADED = "uploaded"
    VALIDATING = "validating"
    EXTRACTING = "extracting"
    CLASSIFYING = "classifying"
    ANALYZING = "analyzing"
    VALIDATING_OUTPUT = "validating_output"
    COMPLETED = "completed"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"


class AnalysisJob(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    filename: str
    mime_type: str
    status: JobStage = JobStage.UPLOADED
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    warnings: list[str] = Field(default_factory=list)
    output: AnalysisResponse | None = None
    user_id: str | None = None
    storage_path: str | None = None
    clarification_responses: list[dict[str, str]] = Field(default_factory=list)

    def touch(self) -> None:
        self.updated_at = datetime.now(timezone.utc)


class ClarificationAnswer(BaseModel):
    question: str
    answer: str


class ClarificationSubmission(BaseModel):
    answers: list[ClarificationAnswer] = Field(default_factory=list)
