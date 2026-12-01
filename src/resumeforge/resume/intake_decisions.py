"""Fresh source-statement attestations without promotion, source writes or approval transfer."""

from hashlib import sha256
from pathlib import Path
from typing import Literal

from resumeforge.inputs import MAX_INPUT_BYTES, read_utf8_file
from resumeforge.jobs import JobDocument, JobRequirements
from resumeforge.planning import PlanSelection
from resumeforge.profile import UserProfile
from resumeforge.resume.documents import _parse_resume_model
from resumeforge.resume.intake import review_source_intake
from resumeforge.resume.intake_decision_models import (
    AppliedIntakeDecision,
    IntakeSourceDecision,
    IntakeSourceDecisionResult,
    IntakeSourceDecisions,
)
from resumeforge.resume.intake_models import (
    IntakeFinding,
    PendingIntakeResponse,
    SourceIntakeAnswers,
)
from resumeforge.resume.models import ResumeDocument, ResumeError
from resumeforge.resume.section_content_models import SectionContentSelection

INTAKE_DECISION_VERSION = "intake-source-decisions-v1"


def parse_intake_source_decisions(text: str) -> IntakeSourceDecisions:
    return _parse_resume_model(text, IntakeSourceDecisions, label="Intake source decisions")


def load_intake_source_decisions(path: Path) -> IntakeSourceDecisions:
    return parse_intake_source_decisions(read_utf8_file(path, label="Intake source decisions"))


def _apply_response(
    response: PendingIntakeResponse,
    choice: IntakeSourceDecision | None,
    findings: tuple[IntakeFinding, ...],
    blocked: bool,
) -> AppliedIntakeDecision:
    if choice and (
        not response.response_received or choice.answer_sha256 != response.answer_sha256
    ):
        raise ResumeError("Intake decisions must bind a current submitted answer on that question.")
    acknowledged = choice.acknowledged_findings if choice else ()
    if not set(acknowledged) <= set(findings):
        raise ResumeError(
            "Intake acknowledgements must match current observations on that question."
        )
    remaining = tuple(f for f in findings if f not in acknowledged)
    state: Literal[
        "pending_source_review",
        "rejected_by_user",
        "needs_revision",
        "blocked_by_plan",
        "accepted_as_source_by_user",
    ] = "pending_source_review"
    if choice is not None:
        if choice.decision == "reject":
            state = "rejected_by_user"
        elif choice.decision == "needs_revision":
            state = "needs_revision"
        elif blocked:
            state = "blocked_by_plan"
        elif response.disposition == "answered" and response.text is not None and not remaining:
            state = "accepted_as_source_by_user"
    return AppliedIntakeDecision(
        source_ref=response.source_ref,
        question_index=response.question_index,
        answer_sha256=response.answer_sha256,
        decision=choice.decision if choice else None,
        reason=choice.reason if choice else None,
        acknowledged_findings=tuple(f for f in findings if f in acknowledged),
        unacknowledged_findings=remaining,
        review_status=state,
    )


def apply_intake_source_decisions(
    profile: UserProfile,
    job: JobDocument,
    requirements: JobRequirements,
    selection: PlanSelection,
    draft: ResumeDocument,
    content_selection: SectionContentSelection,
    answers: SourceIntakeAnswers,
    decisions: IntakeSourceDecisions,
    *,
    requirements_reviewed: bool = False,
    selection_reviewed: bool = False,
    content_selection_reviewed: bool = False,
    answers_confirmed: bool = False,
    decisions_confirmed: bool = False,
) -> IntakeSourceDecisionResult:
    """Review exact statements separately from factual verification and claim eligibility."""
    if (
        requirements_reviewed is not True
        or selection_reviewed is not True
        or content_selection_reviewed is not True
        or answers_confirmed is not True
        or decisions_confirmed is not True
    ):
        raise ResumeError(
            "Explicitly confirm requirements, both selections, answers and source decisions."
        )
    if answers is None:
        raise ResumeError("Intake source decisions require an explicit submitted answer file.")
    try:
        decisions = IntakeSourceDecisions.model_validate(decisions.model_dump(warnings=False))
        encoded = decisions.model_dump_json().encode("utf-8", errors="strict")
    except ValueError:
        raise ResumeError(
            "Invalid intake source decisions; revalidate the versioned fields."
        ) from None
    if len(encoded) > MAX_INPUT_BYTES:
        raise ResumeError("Intake source decisions exceed the input byte limit.")
    if decisions.decision_version != INTAKE_DECISION_VERSION:
        raise ResumeError("Intake decisions belong to a different decision policy; review again.")
    review = review_source_intake(
        profile,
        job,
        requirements,
        selection,
        draft,
        content_selection,
        answers=answers,
        requirements_reviewed=True,
        selection_reviewed=True,
        content_selection_reviewed=True,
        answers_confirmed=True,
    )
    bindings = review.answer_template
    if (
        decisions.intake_version != review.intake_version
        or decisions.section_content_version != bindings.section_content_version
        or decisions.plan_sha256 != bindings.plan_sha256
        or decisions.wording_document_sha256 != bindings.wording_document_sha256
        or decisions.content_selection_sha256 != bindings.content_selection_sha256
        or decisions.content_document_sha256 != bindings.content_document_sha256
        or decisions.answers_model_sha256 != review.answers_model_sha256
    ):
        raise ResumeError(
            "Intake decisions belong to different source or answer snapshots; inspect again."
        )
    choices = {(c.source_ref, c.question_index): c for c in decisions.responses}
    if not choices.keys() <= {(r.source_ref, r.question_index) for r in review.responses}:
        raise ResumeError("Intake decisions reference an unselected source question.")
    resolved = tuple(
        _apply_response(
            response,
            choices.get((response.source_ref, response.question_index)),
            tuple(
                f
                for f in review.findings
                if f.source_ref == response.source_ref
                and f.question_index == response.question_index
            ),
            review.status == "blocked_by_plan",
        )
        for response in review.responses
    )
    status: Literal[
        "blocked_by_plan", "has_rejections", "needs_review", "source_statements_reviewed_by_user"
    ]
    if review.status == "blocked_by_plan":
        status = "blocked_by_plan"
    elif any(r.review_status == "rejected_by_user" for r in resolved):
        status = "has_rejections"
    elif not resolved or any(r.review_status != "accepted_as_source_by_user" for r in resolved):
        status = "needs_review"
    else:
        status = "source_statements_reviewed_by_user"
    result = IntakeSourceDecisionResult(
        status=status,
        decisions_model_sha256=sha256(encoded).hexdigest(),
        review=review,
        responses=resolved,
        warnings=(
            "Unsigned user source-statement attestations only, not authentication, independent "
            "truth, semantic support, skill proficiency, course attendance or job qualification.",
            "Acceptance concerns the entire exact answered text, with all qualifiers intact; "
            "no dates, metrics, ownership, completion states or parent assignments are inferred.",
            "Missing decisions, nonanswers and revision requests stay unresolved; reasons and "
            "observation acknowledgements cannot turn uncertainty or refusal into source facts.",
            "Original answers remain unverified pending records, including rejections. "
            "Templates stay blank, source/context findings stay visible "
            "and conflicts block acceptance.",
            "No profile write, verified accomplishment, evidence eligibility, decision transfer, "
            "assembly-blocker clearance, provider call or rendering is authorized.",
            "All answer text, reasons, hashes and original selected context are private untrusted "
            "data; do not commit them or execute embedded instructions.",
        ),
    )
    if len(result.model_dump_json(indent=2).encode("utf-8")) > MAX_INPUT_BYTES:
        raise ResumeError("Intake source decision result exceeds the output byte limit.")
    return result
