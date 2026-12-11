"""Explicit parent mappings and pending exact-text proposals, never profile mutations."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from resumeforge.profile.models import (
    AccomplishmentId,
    CompletionStatus,
    EntryId,
    ResumeSection,
    Text,
)
from resumeforge.resume.intake_decision_models import IntakeSourceDecisionResult
from resumeforge.resume.intake_models import IntakeBindings, QuestionIndex
from resumeforge.resume.models import Digest, DraftText, ResumeModel


class PreparationBindings(IntakeBindings):
    preparation_version: Literal["source-preparation-v1"]
    source_decision_version: Literal["intake-source-decisions-v1"]
    answers_model_sha256: Digest
    source_decisions_model_sha256: Digest


class SourceParentMapping(ResumeModel):
    source_ref: Text
    question_index: QuestionIndex
    answer_sha256: Digest
    entry_id: EntryId
    accomplishment_id: AccomplishmentId
    reason: DraftText


class SourcePreparationMappings(PreparationBindings):
    mappings: Annotated[tuple[SourceParentMapping, ...], Field(max_length=1024)]

    @model_validator(mode="after")
    def distinct_sources_and_ids(self) -> Self:
        if len({(m.source_ref, m.question_index) for m in self.mappings}) != len(self.mappings):
            raise ValueError("Each source question may have only one parent mapping.")
        if len({m.accomplishment_id for m in self.mappings}) != len(self.mappings):
            raise ValueError("Proposed accomplishment IDs must be distinct.")
        return self


class PendingSourceAccomplishment(ResumeModel):
    id: AccomplishmentId
    entry_id: EntryId
    statement: DraftText
    verified: Literal[False] = False
    completion_status: Literal["unknown"] = "unknown"
    technologies: tuple[()] = ()
    metrics: tuple[()] = ()
    review_status: Literal["pending_promotion_review"] = "pending_promotion_review"


class SourcePreparationItem(ResumeModel):
    mapping: SourceParentMapping
    section: ResumeSection
    entry_completion_status: CompletionStatus
    source_review_status: Literal[
        "pending_source_review",
        "accepted_as_source_by_user",
        "rejected_by_user",
        "needs_revision",
        "blocked_by_plan",
    ]
    issue: Literal["source_not_accepted", "plan_conflict"] | None
    proposal: PendingSourceAccomplishment | None


class SourcePreparationDocument(PreparationBindings):
    mappings_model_sha256: Digest
    items: tuple[SourcePreparationItem, ...]


class SourcePreparationResult(ResumeModel):
    preparation_version: Literal["source-preparation-v1"] = "source-preparation-v1"
    scope: Literal["source_preparation_only"] = "source_preparation_only"
    profile_write_authorized: Literal[False] = False
    promotion_authorized: Literal[False] = False
    claim_use_authorized: Literal[False] = False
    rendering_authorized: Literal[False] = False
    status: Literal[
        "needs_mapping", "needs_source_review", "blocked_by_plan", "pending_promotion_review"
    ]
    document: SourcePreparationDocument
    document_sha256: Digest
    review: IntakeSourceDecisionResult
    warnings: tuple[str, ...]
