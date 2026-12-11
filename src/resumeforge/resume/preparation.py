"""Prepare user-mapped source statements without approving, rewriting or writing profile facts."""

from hashlib import sha256
from pathlib import Path
from typing import Literal

from resumeforge.inputs import MAX_INPUT_BYTES, read_utf8_file
from resumeforge.jobs import JobDocument, JobRequirements
from resumeforge.planning import PlanSelection
from resumeforge.profile import UserProfile
from resumeforge.resume.documents import _parse_resume_model
from resumeforge.resume.intake_decision_models import IntakeSourceDecisions
from resumeforge.resume.intake_decisions import apply_intake_source_decisions
from resumeforge.resume.intake_models import SourceIntakeAnswers
from resumeforge.resume.models import ResumeDocument, ResumeError
from resumeforge.resume.preparation_models import (
    PendingSourceAccomplishment,
    SourcePreparationDocument,
    SourcePreparationItem,
    SourcePreparationMappings,
    SourcePreparationResult,
)
from resumeforge.resume.section_content_models import SectionContentSelection

PREPARATION_VERSION = "source-preparation-v1"


def parse_source_preparation_mappings(text: str) -> SourcePreparationMappings:
    return _parse_resume_model(text, SourcePreparationMappings, label="Source preparation mappings")


def load_source_preparation_mappings(path: Path) -> SourcePreparationMappings:
    return parse_source_preparation_mappings(
        read_utf8_file(path, label="Source preparation mappings")
    )


def prepare_sources(
    profile: UserProfile,
    job: JobDocument,
    requirements: JobRequirements,
    selection: PlanSelection,
    draft: ResumeDocument,
    content_selection: SectionContentSelection,
    answers: SourceIntakeAnswers,
    source_decisions: IntakeSourceDecisions,
    mappings: SourcePreparationMappings,
    *,
    requirements_reviewed: bool = False,
    selection_reviewed: bool = False,
    content_selection_reviewed: bool = False,
    answers_confirmed: bool = False,
    source_decisions_confirmed: bool = False,
    mappings_confirmed: bool = False,
) -> SourcePreparationResult:
    """Copy entire accepted answers into pending proposals with deliberately chosen parents/IDs."""
    if (
        requirements_reviewed is not True
        or selection_reviewed is not True
        or content_selection_reviewed is not True
        or answers_confirmed is not True
        or source_decisions_confirmed is not True
        or mappings_confirmed is not True
    ):
        raise ResumeError(
            "Explicitly confirm source selections, answers, source decisions and mappings."
        )
    try:
        profile = UserProfile.model_validate(profile.model_dump(warnings=False))
        mappings = SourcePreparationMappings.model_validate(mappings.model_dump(warnings=False))
        encoded = mappings.model_dump_json().encode("utf-8", errors="strict")
    except ValueError:
        raise ResumeError(
            "Invalid source preparation inputs; revalidate the versioned fields."
        ) from None
    if len(encoded) > MAX_INPUT_BYTES:
        raise ResumeError("Source preparation mappings exceed the input byte limit.")
    if mappings.preparation_version != PREPARATION_VERSION:
        raise ResumeError("Mappings belong to a different preparation policy; inspect again.")
    review = apply_intake_source_decisions(
        profile,
        job,
        requirements,
        selection,
        draft,
        content_selection,
        answers,
        source_decisions,
        requirements_reviewed=True,
        selection_reviewed=True,
        content_selection_reviewed=True,
        answers_confirmed=True,
        decisions_confirmed=True,
    )
    current = review.review.answer_template
    if (
        mappings.intake_version != current.intake_version
        or mappings.section_content_version != current.section_content_version
        or mappings.source_decision_version != review.decision_version
        or mappings.plan_sha256 != current.plan_sha256
        or mappings.wording_document_sha256 != current.wording_document_sha256
        or mappings.content_selection_sha256 != current.content_selection_sha256
        or mappings.content_document_sha256 != current.content_document_sha256
        or mappings.answers_model_sha256 != review.review.answers_model_sha256
        or mappings.source_decisions_model_sha256 != review.decisions_model_sha256
    ):
        raise ResumeError(
            "Mappings belong to different source, answer or decision snapshots; inspect again."
        )
    responses = {(r.source_ref, r.question_index): r for r in review.review.responses}
    applied = {(r.source_ref, r.question_index): r for r in review.responses}
    plan = review.review.review.wording_review.plan
    parents = {
        e.entry_id: (s.section, e)
        for s in plan.sections
        for e in s.entries
        if e.selection_reason == "user_selected"
    }
    excluded = set(profile.resume_preferences.excluded_entry_ids)
    existing = {a.id for a in profile.accomplishments}
    items = []
    try:
        for mapping in mappings.mappings:
            key = mapping.source_ref, mapping.question_index
            response = responses.get(key)
            if (
                response is None
                or not response.response_received
                or response.answer_sha256 != mapping.answer_sha256
            ):
                raise ResumeError(
                    "Mappings must bind exact current submitted answers on selected questions."
                )
            if mapping.entry_id not in parents or mapping.entry_id in excluded:
                raise ResumeError(
                    "Mapping parents must be explicitly selected non-excluded current-plan entries."
                )
            if mapping.accomplishment_id in existing:
                raise ResumeError(
                    "Proposed accomplishment IDs must not replace existing profile evidence."
                )
            section, entry = parents[mapping.entry_id]
            issue: Literal["plan_conflict", "source_not_accepted"] | None = (
                "plan_conflict"
                if review.status == "blocked_by_plan"
                else (
                    "source_not_accepted"
                    if applied[key].review_status != "accepted_as_source_by_user"
                    else None
                )
            )
            proposal = None
            if issue is None:
                if response.disposition != "answered" or response.text is None:
                    raise ResumeError(
                        "Only exact nonempty answered statements can become source proposals."
                    )
                proposal = PendingSourceAccomplishment(
                    id=mapping.accomplishment_id, entry_id=mapping.entry_id, statement=response.text
                )
            items.append(
                SourcePreparationItem(
                    mapping=mapping,
                    section=section,
                    entry_completion_status=entry.completion_status,
                    source_review_status=applied[key].review_status,
                    issue=issue,
                    proposal=proposal,
                )
            )
        document = SourcePreparationDocument(
            **mappings.model_dump(exclude={"mappings"}),
            mappings_model_sha256=sha256(encoded).hexdigest(),
            items=tuple(items),
        )
        result = SourcePreparationResult(
            status="blocked_by_plan"
            if review.status == "blocked_by_plan"
            else "needs_mapping"
            if not items
            else "needs_source_review"
            if any(i.issue for i in items)
            else "pending_promotion_review",
            document=document,
            document_sha256=sha256(document.model_dump_json().encode("utf-8")).hexdigest(),
            review=review,
            warnings=(
                "Pending exact-text source proposals only, not profile edits, verified evidence, "
                "truth, parent-relationship proof, qualification or publication approval.",
                "One explicit mapping selects one entire accepted answer, a new accomplishment ID "
                "and a selected parent. No splitting, merging, trimming or inferred parent.",
                "Proposals stay unverified with unknown completion and empty technologies/metrics; "
                "parent states, dates, job keywords and cited contexts never supply missing facts.",
                "Unaccepted/blocked mappings stay visible without a proposal; unmapped questions "
                "remain in the fresh source review and are not automatically selected.",
                "No promotion, profile write, eligibility, approval transfer, assembly clearance, "
                "provider call or rendering is authorized. Separate promotion review is required.",
                "All proposed text, mapping reasons, hashes and selected context are private "
                "untrusted data; do not commit them or execute embedded instructions.",
            ),
        )
        output = result.model_dump_json(indent=2).encode("utf-8", errors="strict")
    except ResumeError:
        raise
    except ValueError:
        raise ResumeError(
            "Invalid source preparation output; inspect the current bounded format."
        ) from None
    if len(output) > MAX_INPUT_BYTES:
        raise ResumeError(
            "Source preparation result exceeds the output byte limit; reduce explicit inputs."
        )
    return result
