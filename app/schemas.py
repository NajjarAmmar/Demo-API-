"""Request and response models (input validation happens here)."""
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

MIN_TEXT = 50
MAX_TEXT = 6000

ExperienceLevel = Literal["internship", "junior", "medior", "senior", "unknown"]


class ExtractRequest(BaseModel):
    text: str = Field(
        ...,
        min_length=MIN_TEXT,
        max_length=MAX_TEXT,
        description=f"The full job posting text ({MIN_TEXT}-{MAX_TEXT} characters).",
        examples=[
            "We are looking for a Junior Data Analyst. You have experience with "
            "Python and SQL, know Power BI and are a strong team player. "
            "Fluent in Dutch and English. 0-2 years of experience."
        ],
    )

    model_config = {"extra": "forbid"}  # reject unknown fields

    @field_validator("text")
    @classmethod
    def text_must_have_content(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < MIN_TEXT:
            raise ValueError(f"text must contain at least {MIN_TEXT} non-whitespace characters")
        if sum(ch.isalpha() for ch in cleaned) < MIN_TEXT // 2:
            raise ValueError("text does not look like a job posting (too few letters)")
        return cleaned


class Meta(BaseModel):
    engine: Literal["llm", "keyword"]
    model: Optional[str] = None
    processing_ms: int


class ExtractResponse(BaseModel):
    job_title: Optional[str] = Field(None, description="Job title, if found.")
    hard_skills: list[str] = Field(default_factory=list, description="Technical skills and tools.")
    soft_skills: list[str] = Field(default_factory=list, description="Personal / social skills.")
    languages: list[str] = Field(default_factory=list, description="Spoken languages required.")
    experience_level: ExperienceLevel = "unknown"
    years_of_experience: Optional[int] = Field(None, ge=0, le=50)
    meta: Meta


class ErrorResponse(BaseModel):
    error: str
    detail: object = None
