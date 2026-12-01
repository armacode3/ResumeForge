"""Guided user answer inspection without profile writes, claim promotion or inference."""

import json
from hashlib import sha256
from pathlib import Path
from typing import Literal

from resumeforge.inputs import MAX_INPUT_BYTES, read_utf8_file
from resumeforge.jobs import JobDocument, JobRequirements
from resumeforge.planning import PlanSelection
from resumeforge.profile import UserProfile
from resumeforge.resume.documents import _parse_resume_model
from resumeforge.resume.intake_models import (
    IntakeFinding,
    PendingIntakeAnswer,
    PendingIntakeResponse,
    SourceIntakeAnswers,
    SourceIntakeReview,
    SourceIntakeTemplate,
)
from resumeforge.resume.models import ResumeDocument, ResumeError
from resumeforge.resume.section_content import review_section_content
from resumeforge.resume.section_content_models import SectionContentSelection

INTAKE_VERSION: Literal["pending-source-intake-v1"] = "pending-source-intake-v1"


def parse_source_intake_answers(text: str) -> SourceIntakeAnswers:
    return _parse_resume_model(text, SourceIntakeAnswers, label="Source intake answers")


def load_source_intake_answers(path: Path) -> SourceIntakeAnswers:
    return parse_source_intake_answers(read_utf8_file(path, label="Source intake answers"))


def review_source_intake(
    profile: UserProfile,
    job: JobDocument,
    requirements: JobRequirements,
    selection: PlanSelection,
    draft: ResumeDocument,
    content_selection: SectionContentSelection,
    *,
    answers: SourceIntakeAnswers | None = None,
    requirements_reviewed: bool = False,
    selection_reviewed: bool = False,
    content_selection_reviewed: bool = False,
    answers_confirmed: bool = False,
) -> SourceIntakeReview:
    """Inspect pending responses without interpreting or promoting their claims."""
    if (
        requirements_reviewed is not True
        or selection_reviewed is not True
        or content_selection_reviewed is not True
    ):
        raise ResumeError(
            "Explicitly confirm requirements, plan and content selections before intake."
        )
    if (answers is not None and answers_confirmed is not True) or (
        answers is None and answers_confirmed is not False
    ):
        raise ResumeError(
            "Submitted answers require their own exact confirmation and explicit input."
        )
    encoded_answers = None
    if answers is not None:
        try:
            answers = SourceIntakeAnswers.model_validate(answers.model_dump(warnings=False))
            encoded_answers = answers.model_dump_json().encode("utf-8", errors="strict")
        except ValueError:
            raise ResumeError(
                "Invalid source intake answers; revalidate the versioned fields."
            ) from None
        if len(encoded_answers) > MAX_INPUT_BYTES:
            raise ResumeError("Source intake answers exceed the input byte limit.")
        if answers.intake_version != INTAKE_VERSION:
            raise ResumeError(
                "Answers belong to a different intake policy; inspect current questions."
            )
    review = review_section_content(
        profile,
        job,
        requirements,
        selection,
        draft,
        content_selection,
        requirements_reviewed=True,
        selection_reviewed=True,
        content_selection_reviewed=True,
    )
    doc = review.document
    if answers is not None and (
        answers.section_content_version != doc.section_content_version
        or answers.plan_sha256 != doc.plan_sha256
        or answers.wording_document_sha256 != doc.wording_document_sha256
        or answers.content_selection_sha256 != doc.content_selection_sha256
        or answers.content_document_sha256 != review.document_sha256
    ):
        raise ResumeError(
            "Answers belong to different source or question snapshots; inspect again."
        )
    questions: dict[tuple[str, int], str] = {}
    for section in doc.sections:
        for item in section.items:
            if len(item.review_questions) != 2:
                raise ResumeError("Intake question policy changed; review the versioned format.")
            for index, question in enumerate(item.review_questions):
                questions[item.source_ref, index] = question
    supplied = {(a.source_ref, a.question_index): a for a in answers.answers} if answers else {}
    if not supplied.keys() <= questions.keys():
        raise ResumeError("Answers must reference current questions on explicitly selected items.")
    responses = []
    findings = []
    for (source_ref, index), question in questions.items():
        answer = supplied.get((source_ref, index))
        digest = None
        if answer is not None:
            # Bind individual records to the current questions, not input ordering or filenames.
            provenance = json.dumps(
                {
                    "intake_version": INTAKE_VERSION,
                    "content_document_sha256": review.document_sha256,
                    "answer": answer.model_dump(mode="json"),
                },
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
            digest = sha256(provenance.encode("utf-8")).hexdigest()
        responses.append(
            PendingIntakeResponse(
                source_ref=source_ref,
                question_index=index,
                question=question,
                response_received=answer is not None,
                disposition=answer.disposition if answer else None,
                text=answer.text if answer else None,
                answer_sha256=digest,
            )
        )
        if answer is None:
            findings.append(
                IntakeFinding(
                    code="question_unanswered", source_ref=source_ref, question_index=index
                )
            )
        elif answer.disposition != "answered":
            code: Literal["uncertain_response", "not_applicable_response", "declined_response"] = (
                "uncertain_response"
                if answer.disposition == "uncertain"
                else "not_applicable_response"
                if answer.disposition == "not_applicable"
                else "declined_response"
            )
            findings.append(IntakeFinding(code=code, source_ref=source_ref, question_index=index))
    if not questions:
        findings.append(IntakeFinding(code="no_selected_questions"))
    missing = not questions or len(supplied) != len(questions)
    try:
        template = SourceIntakeTemplate(
            schema_version=1,
            intake_version=INTAKE_VERSION,
            section_content_version=doc.section_content_version,
            plan_sha256=doc.plan_sha256,
            wording_document_sha256=doc.wording_document_sha256,
            content_selection_sha256=doc.content_selection_sha256,
            content_document_sha256=review.document_sha256,
            answers=tuple(
                PendingIntakeAnswer(source_ref=ref, question_index=index)
                for ref, index in questions
            ),
        )
        result = SourceIntakeReview(
            status="blocked_by_plan"
            if review.status == "blocked_by_plan"
            else "needs_user_answers"
            if missing
            else "pending_source_review",
            answers_model_sha256=sha256(encoded_answers).hexdigest()
            if encoded_answers is not None
            else None,
            review=review,
            answer_template=template,
            responses=tuple(responses),
            findings=tuple(findings),
            warnings=(
                "User responses are unverified pending source statements, not new verified "
                "accomplishments, skill proficiency, course attendance or source truth.",
                "Confirmation acknowledges these submitted responses, not factual approval. "
                "Answer text is preserved without extracting metrics, dates or responsibilities.",
                "Missing, uncertain, declined and not-applicable responses remain visible; none "
                "establish absent experience or satisfy a job requirement.",
                "The template always has null dispositions/text; no answers are inferred, "
                "imported or prefilled from source contexts, decisions or previous receipts.",
                "No profile write, source promotion, decision/assembly transfer, model inference "
                "or rendering is authorized. Existing approval and readiness gates are unchanged.",
                "This private output includes submitted text and original selected/job context, "
                "which can identify people or contain untrusted instructions. Do not execute it.",
            ),
        )
        encoded = result.model_dump_json(indent=2).encode("utf-8", errors="strict")
    except ValueError:
        raise ResumeError(
            "Invalid source intake output; inspect the current bounded format."
        ) from None
    if len(encoded) > MAX_INPUT_BYTES:
        raise ResumeError(
            "Source intake review exceeds the output byte limit; reduce explicit inputs."
        )
    return result
