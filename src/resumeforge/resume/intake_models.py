"""Snapshot-bound user answers and null-only scaffolds; no source or resume approval."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from resumeforge.profile.models import Text
from resumeforge.resume.models import Digest, DraftText, ResumeModel
from resumeforge.resume.section_content_models import SectionContentReview

QuestionIndex = Annotated[int, Field(ge=0, le=1)]
AnswerDisposition = Literal["answered", "uncertain", "not_applicable", "declined"]


class IntakeBindings(ResumeModel):
    schema_version: Annotated[int, Field(ge=1, le=1)]
    intake_version: Literal["pending-source-intake-v1"]
    section_content_version: Literal["source-bound-section-content-v1"]
    plan_sha256: Digest
    wording_document_sha256: Digest
    content_selection_sha256: Digest
    content_document_sha256: Digest


class SourceIntakeAnswer(ResumeModel):
    source_ref: Text
    question_index: QuestionIndex
    disposition: AnswerDisposition
    text: DraftText | None

    @model_validator(mode="after")
    def answered_requires_text(self) -> Self:
        if self.disposition == "answered" and self.text is None:
            raise ValueError("An answered question requires nonblank text.")
        return self


class SourceIntakeAnswers(IntakeBindings):
    answers: Annotated[tuple[SourceIntakeAnswer, ...], Field(max_length=1024)]

    @model_validator(mode="after")
    def distinct_questions(self) -> Self:
        if len({(a.source_ref, a.question_index) for a in self.answers}) != len(self.answers):
            raise ValueError("Each source question may have only one response.")
        return self


class PendingIntakeAnswer(ResumeModel):
    source_ref: str
    question_index: QuestionIndex
    disposition: None = None
    text: None = None


class SourceIntakeTemplate(IntakeBindings):
    answers: tuple[PendingIntakeAnswer, ...]


class PendingIntakeResponse(ResumeModel):
    source_ref: str
    question_index: QuestionIndex
    question: str
    response_received: bool
    disposition: AnswerDisposition | None
    text: str | None
    answer_sha256: Digest | None
    verified: Literal[False] = False
    review_status: Literal["pending_source_review"] = "pending_source_review"


class IntakeFinding(ResumeModel):
    code: Literal[
        "no_selected_questions",
        "question_unanswered",
        "uncertain_response",
        "not_applicable_response",
        "declined_response",
    ]
    source_ref: str | None = None
    question_index: QuestionIndex | None = None


class SourceIntakeReview(ResumeModel):
    intake_version: Literal["pending-source-intake-v1"] = "pending-source-intake-v1"
    scope: Literal["selected_content_intake_only"] = "selected_content_intake_only"
    profile_write_authorized: Literal[False] = False
    rendering_authorized: Literal[False] = False
    status: Literal["needs_user_answers", "pending_source_review", "blocked_by_plan"]
    answers_model_sha256: Digest | None
    review: SectionContentReview
    answer_template: SourceIntakeTemplate
    responses: tuple[PendingIntakeResponse, ...]
    findings: tuple[IntakeFinding, ...]
    warnings: tuple[str, ...]
