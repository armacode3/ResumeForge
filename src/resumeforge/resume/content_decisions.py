"""Reapply exact content choices to current source snapshots, preserving every pending record."""

from hashlib import sha256
from pathlib import Path
from typing import Literal

from resumeforge.inputs import MAX_INPUT_BYTES, read_utf8_file
from resumeforge.jobs import JobDocument, JobRequirements
from resumeforge.planning import PlanSelection
from resumeforge.profile import UserProfile
from resumeforge.resume.content_decision_models import (
    AppliedContentDecision,
    SectionContentDecision,
    SectionContentDecisionResult,
    SectionContentDecisions,
)
from resumeforge.resume.documents import _parse_resume_model
from resumeforge.resume.models import ResumeDocument, ResumeError
from resumeforge.resume.section_content import review_section_content
from resumeforge.resume.section_content_models import (
    ContentSection,
    SectionContentFinding,
    SectionContentItem,
    SectionContentSelection,
)

CONTENT_DECISION_VERSION = "section-content-decisions-v1"


def parse_section_content_decisions(text: str) -> SectionContentDecisions:
    return _parse_resume_model(text, SectionContentDecisions, label="Section content decisions")


def load_section_content_decisions(path: Path) -> SectionContentDecisions:
    return parse_section_content_decisions(read_utf8_file(path, label="Section content decisions"))


def _apply_item(
    section: ContentSection,
    item: SectionContentItem,
    choice: SectionContentDecision | None,
    findings: tuple[SectionContentFinding, ...],
    blocked: bool,
) -> AppliedContentDecision:
    passages = {p.accomplishment_id: p for p in choice.source_passages} if choice else {}
    contexts = {c.accomplishment_id: c for c in item.cited_context}
    if not passages.keys() <= contexts.keys():
        raise ResumeError("Content passages must reference this item's current cited contexts.")
    for reference, passage in passages.items():
        span = passage.source_span
        statement = contexts[reference].source_statement
        if (
            span.end <= span.start
            or span.end > len(statement)
            or not span.text.strip()
            or statement[span.start : span.end] != span.text
        ):
            raise ResumeError(
                "Content passages must exactly match nonempty spans of cited source statements."
            )
    acknowledged = choice.acknowledged_findings if choice else ()
    if not set(acknowledged) <= set(findings):
        raise ResumeError("Content acknowledgements must match current observations on that item.")
    if choice and (
        (section == "skills" and choice.context_disposition == "recorded_course_name_only")
        or (section == "coursework" and choice.context_disposition == "cited_usage_reviewed")
    ):
        raise ResumeError("Content context disposition does not match the selected item's section.")
    unacknowledged = tuple(f for f in findings if f not in acknowledged)
    unreviewed = tuple(ref for ref in contexts if ref not in passages)
    resolved = bool(
        choice
        and not unreviewed
        and (
            (
                section == "skills"
                and contexts
                and choice.context_disposition == "cited_usage_reviewed"
            )
            or (
                section == "coursework"
                and choice.context_disposition == "recorded_course_name_only"
            )
        )
    )
    state: Literal["pending_review", "approved_by_user", "rejected_by_user", "blocked_by_plan"]
    if choice is None:
        state = "pending_review"
    elif choice.decision == "reject":
        state = "rejected_by_user"
    elif blocked:
        state = "blocked_by_plan"
    elif unacknowledged or not resolved:
        state = "pending_review"
    else:
        state = "approved_by_user"
    return AppliedContentDecision(
        source_ref=item.source_ref,
        decision=choice.decision if choice else None,
        reason=choice.reason if choice else None,
        context_disposition=choice.context_disposition if choice else None,
        source_passages=tuple(passages[ref] for ref in contexts if ref in passages),
        acknowledged_findings=tuple(f for f in findings if f in acknowledged),
        unacknowledged_findings=unacknowledged,
        unreviewed_accomplishment_ids=unreviewed,
        context_review_complete=resolved,
        review_status=state,
    )


def apply_section_content_decisions(
    profile: UserProfile,
    job: JobDocument,
    requirements: JobRequirements,
    selection: PlanSelection,
    draft: ResumeDocument,
    content_selection: SectionContentSelection,
    decisions: SectionContentDecisions,
    *,
    requirements_reviewed: bool = False,
    selection_reviewed: bool = False,
    content_selection_reviewed: bool = False,
    decisions_confirmed: bool = False,
) -> SectionContentDecisionResult:
    """Keep skill usage/source passages and course-name-only assertions separate from facts."""
    if (
        requirements_reviewed is not True
        or selection_reviewed is not True
        or content_selection_reviewed is not True
        or decisions_confirmed is not True
    ):
        raise ResumeError("Explicitly confirm requirements, both selections and content decisions.")
    try:
        decisions = SectionContentDecisions.model_validate(decisions.model_dump(warnings=False))
        encoded = decisions.model_dump_json().encode("utf-8", errors="strict")
    except ValueError:
        raise ResumeError(
            "Invalid section content decisions; revalidate the versioned fields."
        ) from None
    if len(encoded) > MAX_INPUT_BYTES:
        raise ResumeError("Section content decisions exceed the input byte limit.")
    if decisions.decision_version != CONTENT_DECISION_VERSION:
        raise ResumeError("Content decisions belong to a different decision policy; review again.")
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
    if decisions.section_content_version != doc.section_content_version:
        raise ResumeError(
            "Content decisions belong to a different inspection policy; review again."
        )
    if (
        decisions.plan_sha256 != doc.plan_sha256
        or decisions.wording_document_sha256 != doc.wording_document_sha256
        or decisions.content_selection_sha256 != doc.content_selection_sha256
        or decisions.content_document_sha256 != review.document_sha256
    ):
        raise ResumeError("Content decisions belong to a different source snapshot; inspect again.")
    choices = {c.source_ref: c for c in decisions.items}
    if not choices.keys() <= {i.source_ref for s in doc.sections for i in s.items}:
        raise ResumeError("Content decisions reference an unselected source item.")
    resolved = tuple(
        _apply_item(
            s.section,
            item,
            choices.get(item.source_ref),
            tuple(f for f in review.findings if f.source_ref == item.source_ref),
            review.status == "blocked_by_plan",
        )
        for s in doc.sections
        for item in s.items
    )
    status: Literal[
        "needs_review", "has_rejections", "blocked_by_plan", "section_content_approved_by_user"
    ]
    if review.status == "blocked_by_plan":
        status = "blocked_by_plan"
    elif any(i.review_status == "rejected_by_user" for i in resolved):
        status = "has_rejections"
    elif (
        not resolved
        or any(not s.items for s in doc.sections)
        or any(i.review_status != "approved_by_user" for i in resolved)
    ):
        status = "needs_review"
    else:
        status = "section_content_approved_by_user"
    result = SectionContentDecisionResult(
        decision_version=CONTENT_DECISION_VERSION,
        status=status,
        decisions_model_sha256=sha256(encoded).hexdigest(),
        review=review,
        items=resolved,
        warnings=(
            "Local user attestations, not authenticated identity, source promotion, "
            "semantic support, proficiency, qualification or full-resume approval.",
            "Skills attest only to user-reviewed cited usage; exact source passages do not prove "
            "equivalence or personal responsibility. Reasons cannot waive missing cited usage.",
            "Coursework scope is recorded name only, not attendance, enrollment, completion, "
            "grades, institution or demonstrated skill. Project citations do not establish these.",
            "Observations, questions, missing context and source/wording states remain visible and "
            "pending. Acknowledgement does not resolve observations or prove support.",
            "No new answers/facts, cross-scope approvals, provider calls or rendering authority.",
        ),
    )
    if len(result.model_dump_json(indent=2).encode("utf-8")) > MAX_INPUT_BYTES:
        raise ResumeError("Section content decision result exceeds the output byte limit.")
    return result
