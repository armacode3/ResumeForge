"""Unsigned review of exact intake statements, never verified facts or claim permission."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from resumeforge.profile.models import Text
from resumeforge.resume.intake_models import (
    IntakeBindings,
    IntakeFinding,
    QuestionIndex,
    SourceIntakeReview,
)
from resumeforge.resume.models import Digest, DraftText, ResumeModel

IntakeChoice = Literal["accept_as_source", "reject", "needs_revision"]


class IntakeSourceDecision(ResumeModel):
    source_ref: Text
    question_index: QuestionIndex
    answer_sha256: Digest
    decision: IntakeChoice
    reason: DraftText
    acknowledged_findings: Annotated[tuple[IntakeFinding, ...], Field(max_length=1)]


class IntakeSourceDecisions(IntakeBindings):
    decision_version: Literal["intake-source-decisions-v1"]
    answers_model_sha256: Digest
    responses: Annotated[tuple[IntakeSourceDecision, ...], Field(max_length=1024)]

    @model_validator(mode="after")
    def distinct_questions(self) -> Self:
        if len({(r.source_ref, r.question_index) for r in self.responses}) != len(self.responses):
            raise ValueError("Each source question may have only one decision.")
        return self


class AppliedIntakeDecision(ResumeModel):
    source_ref: str
    question_index: QuestionIndex
    answer_sha256: Digest | None
    decision: IntakeChoice | None
    reason: str | None
    acknowledged_findings: tuple[IntakeFinding, ...]
    unacknowledged_findings: tuple[IntakeFinding, ...]
    review_status: Literal[
        "pending_source_review",
        "accepted_as_source_by_user",
        "rejected_by_user",
        "needs_revision",
        "blocked_by_plan",
    ]


class IntakeSourceDecisionResult(ResumeModel):
    decision_version: Literal["intake-source-decisions-v1"] = "intake-source-decisions-v1"
    scope: Literal["intake_source_statements_only"] = "intake_source_statements_only"
    profile_write_authorized: Literal[False] = False
    claim_use_authorized: Literal[False] = False
    rendering_authorized: Literal[False] = False
    status: Literal[
        "needs_review", "has_rejections", "blocked_by_plan", "source_statements_reviewed_by_user"
    ]
    decisions_model_sha256: Digest
    review: SourceIntakeReview
    responses: tuple[AppliedIntakeDecision, ...]
    warnings: tuple[str, ...]
