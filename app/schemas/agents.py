"""Pydantic schemas for structured outputs of Research, Planning, Writing, and Review agents."""

from pydantic import BaseModel, Field


class ResearchFindingItem(BaseModel):
    """A single factual finding backed by source URLs."""

    topic: str = Field(..., min_length=1)
    summary: str = Field(..., min_length=1)
    source_urls: list[str] = Field(default_factory=list)
    confidence: str = Field(default="medium")


class ResearchFindingsOutput(BaseModel):
    """Structured output produced by the Research Agent."""

    findings: list[ResearchFindingItem] = Field(default_factory=list)
    evidence_gaps: list[str] = Field(default_factory=list)
    conflicting_claims: list[str] = Field(default_factory=list)


class OutlineSection(BaseModel):
    """A single section in the planned report outline."""

    title: str = Field(..., min_length=1)
    objective: str = Field(..., min_length=1)
    subsections: list[str] = Field(default_factory=list)
    key_points: list[str] = Field(default_factory=list)


class ReportOutlineOutput(BaseModel):
    """Structured output produced by the Planning Agent."""

    report_title: str = Field(..., min_length=1)
    key_themes: list[str] = Field(default_factory=list)
    sections: list[OutlineSection] = Field(..., min_length=1)


class ReportSectionContent(BaseModel):
    """A drafted section of the research report."""

    title: str = Field(..., min_length=1)
    body: str = Field(..., min_length=1)
    citations: list[str] = Field(default_factory=list)


class DraftReportOutput(BaseModel):
    """Structured output produced by the Writing Agent."""

    title: str = Field(..., min_length=1)
    executive_summary: str = Field(..., min_length=1)
    sections: list[ReportSectionContent] = Field(..., min_length=1)
    references: list[str] = Field(default_factory=list)
    markdown: str = Field(..., min_length=1)


class ReviewResultOutput(BaseModel):
    """Structured evaluation produced by the Review Agent."""

    approved: bool
    quality_score: float = Field(..., ge=0.0, le=10.0)
    strengths: list[str] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)
    unsupported_claims: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    revision_instructions: str = Field(default="")
