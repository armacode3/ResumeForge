"""Narrow, unsigned skill-usage/course-name attestations, never new profile facts."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from resumeforge.profile.models import AccomplishmentId, Text
from resumeforge.resume.models import Digest, DraftText, ResumeModel, ReviewSpan
from resumeforge.resume.section_content_models import SectionContentFinding, SectionContentReview

ContextDisposition = Literal[
    "cited_usage_reviewed", "recorded_course_name_only", "not_used", "uncertain", "needs_revision"
]


class ContentSourcePassage(ResumeModel):
    accomplishment_id: AccomplishmentId
    source_span: ReviewSpan


class SectionContentDecision(ResumeModel):
    source_ref: Text
    decision: Literal["approve", "reject"]
    reason: DraftText
    context_disposition: ContextDisposition
    source_passages: Annotated[tuple[ContentSourcePassage, ...], Field(max_length=32)]
    acknowledged_findings: Annotated[tuple[SectionContentFinding, ...], Field(max_length=34)]

    @model_validator(mode="after")
    def distinct_review_records(self) -> Self:
        if len({p.accomplishment_id for p in self.source_passages}) != len(self.source_passages):
            raise ValueError("Each cited context may have only one review passage.")
        if len(set(self.acknowledged_findings)) != len(self.acknowledged_findings):
            raise ValueError("Observation acknowledgements must be distinct.")
        return self


class SectionContentDecisions(ResumeModel):
    schema_version: Annotated[int, Field(ge=1, le=1)]
    decision_version: Literal["section-content-decisions-v1"]
    section_content_version: Literal["source-bound-section-content-v1"]
    plan_sha256: Digest
    wording_document_sha256: Digest
    content_selection_sha256: Digest
    content_document_sha256: Digest
    items: Annotated[tuple[SectionContentDecision, ...], Field(max_length=512)]

    @model_validator(mode="after")
    def distinct_items(self) -> Self:
        if len({item.source_ref for item in self.items}) != len(self.items):
            raise ValueError("Each content item may have only one decision.")
        return self


class AppliedContentDecision(ResumeModel):
    source_ref: str
    decision: Literal["approve", "reject"] | None
    reason: str | None
    context_disposition: ContextDisposition | None
    source_passages: tuple[ContentSourcePassage, ...]
    acknowledged_findings: tuple[SectionContentFinding, ...]
    unacknowledged_findings: tuple[SectionContentFinding, ...]
    unreviewed_accomplishment_ids: tuple[str, ...]
    context_review_complete: bool
    review_status: Literal[
        "pending_review", "approved_by_user", "rejected_by_user", "blocked_by_plan"
    ]


class ContentAttestations(ResumeModel):
    decision_version: str
    scope: Literal["selected_section_content_only"] = "selected_section_content_only"
    rendering_authorized: Literal[False] = False
    status: Literal[
        "needs_review", "has_rejections", "blocked_by_plan", "section_content_approved_by_user"
    ]
    decisions_model_sha256: Digest
    items: tuple[AppliedContentDecision, ...]
    warnings: tuple[str, ...]


class SectionContentDecisionResult(ContentAttestations):
    review: SectionContentReview
