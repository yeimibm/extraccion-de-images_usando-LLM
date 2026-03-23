from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class AnalysisStatus(StrEnum):
    SUCCESS = "success"
    NEEDS_REVIEW = "needs_review"
    ERROR = "error"


class DocumentType(StrEnum):
    LAB_RESULT = "lab_result"
    MEDICAL_DOCUMENT = "medical_document"


class ToolTraceItem(BaseModel):
    tool: str
    reason: str
    success: bool


class ReportedValue(BaseModel):
    parameter: str
    value: str
    unit: str | None = None
    reference_range: str | None = None
    out_of_range: bool = False
    interpretation: Literal["low", "normal", "high", "unknown"] = "unknown"


class ExtractedData(BaseModel):
    patient_name: str | None = None
    exam_date: str | None = None
    laboratory_name: str | None = None
    exam_name: str | None = None
    reported_values: list[ReportedValue] = Field(default_factory=list)
    observations: list[str] = Field(default_factory=list)
    raw_text_excerpt: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class AnalysisResponse(BaseModel):
    status: AnalysisStatus
    document_type: DocumentType
    summary: str
    extracted_data: ExtractedData | dict = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    needs_clarification: bool = False
    clarifying_questions: list[str] = Field(default_factory=list)
    tool_trace: list[ToolTraceItem] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_clarification_rules(self) -> "AnalysisResponse":
        if self.needs_clarification and len(self.clarifying_questions) < 2:
            raise ValueError("When needs_clarification is true, at least 2 questions are required.")
        if not self.needs_clarification and self.clarifying_questions:
            raise ValueError("clarifying_questions must be empty when needs_clarification is false.")
        return self
