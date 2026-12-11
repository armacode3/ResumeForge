"""Narrow user permission for exact prepared additions, never verification or profile writes."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from resumeforge.profile.models import AccomplishmentId
from resumeforge.resume.models import Digest, DraftText, ResumeModel
from resumeforge.resume.preparation_models import SourcePreparationResult

PromotionChoice = Literal["approve_addition", "reject", "needs_revision"]


class SourcePromotionDecision(ResumeModel):
    accomplishment_id: AccomplishmentId
    decision: PromotionChoice
    reason: DraftText
    statement_confirmed: bool
    parent_relationship_confirmed: bool


class SourcePromotionDecisions(ResumeModel):
    schema_version: Annotated[int, Field(ge=1, le=1)]
    promotion_version: Literal["source-promotion-decisions-v1"]
    preparation_version: Literal["source-preparation-v1"]
    plan_sha256: Digest
    preparation_document_sha256: Digest
    mappings_model_sha256: Digest
    source_decisions_model_sha256: Digest
    additions: Annotated[tuple[SourcePromotionDecision, ...], Field(max_length=1024)]

    @model_validator(mode="after")
    def distinct_additions(self) -> Self:
        if len({a.accomplishment_id for a in self.additions}) != len(self.additions):
            raise ValueError("Each proposed addition may have only one promotion decision.")
        return self


class AppliedSourcePromotion(ResumeModel):
    accomplishment_id: str
    decision: PromotionChoice | None
    reason: str | None
    statement_confirmed: bool | None
    parent_relationship_confirmed: bool | None
    addition_authorized: bool
    review_status: Literal[
        "pending_promotion_review",
        "approved_for_profile_addition",
        "rejected_by_user",
        "needs_revision",
        "blocked_by_plan",
    ]


class SourcePromotionResult(ResumeModel):
    promotion_version: Literal["source-promotion-decisions-v1"] = "source-promotion-decisions-v1"
    scope: Literal["prepared_profile_additions_only"] = "prepared_profile_additions_only"
    profile_write_authorized: Literal[False] = False
    claim_use_authorized: Literal[False] = False
    rendering_authorized: Literal[False] = False
    promotion_authorized: bool
    status: Literal[
        "needs_review", "has_rejections", "blocked_by_plan", "profile_additions_approved_by_user"
    ]
    decisions_model_sha256: Digest
    review: SourcePreparationResult
    additions: tuple[AppliedSourcePromotion, ...]
    warnings: tuple[str, ...]
