"""User-reviewed source passages and course-name-only attestations cannot promote facts."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from resumeforge.jobs import JobDocument, JobRequirements
from resumeforge.planning import PlanSelection
from resumeforge.profile import UserProfile
from resumeforge.resume import (
    AssemblyResult,
    MetadataSelection,
    ResumeDocument,
    ResumeError,
    SectionContentDecisionResult,
    SectionContentDecisions,
    SectionContentSelection,
    apply_section_content_decisions,
    assemble_resume,
    load_section_content_decisions,
    parse_metadata_decisions,
    parse_review_decisions,
    parse_section_content_decisions,
    parse_section_content_selection,
    review_metadata,
    review_resume,
    review_section_content,
)
from resumeforge.resume.section_content_models import SectionContentReview


def decisions_for(review: SectionContentReview) -> SectionContentDecisions:
    doc = review.document
    return parse_section_content_decisions(
        json.dumps(
            {
                "schema_version": 1,
                "decision_version": "section-content-decisions-v1",
                "section_content_version": doc.section_content_version,
                "plan_sha256": doc.plan_sha256,
                "wording_document_sha256": doc.wording_document_sha256,
                "content_selection_sha256": doc.content_selection_sha256,
                "content_document_sha256": review.document_sha256,
                "items": [
                    {
                        "source_ref": i.source_ref,
                        "decision": "approve",
                        "reason": "Synthetic user assertion only; not support or attendance proof.",
                        "context_disposition": "cited_usage_reviewed"
                        if s.section == "skills"
                        else "recorded_course_name_only",
                        "source_passages": [
                            {
                                "accomplishment_id": c.accomplishment_id,
                                "source_span": {
                                    "start": 0,
                                    "end": len(c.source_statement),
                                    "text": c.source_statement,
                                },
                            }
                            for c in i.cited_context
                        ],
                        "acknowledged_findings": [
                            f.model_dump(mode="json")
                            for f in review.findings
                            if f.source_ref == i.source_ref
                        ],
                    }
                    for s in doc.sections
                    for i in s.items
                ],
            }
        )
    )


@dataclass
class DecisionInputs:
    profile: UserProfile
    job: JobDocument
    requirements: JobRequirements
    selection: PlanSelection
    draft: ResumeDocument
    content: SectionContentSelection

    def reseed(self) -> None:
        self.draft = review_resume(
            self.profile,
            self.job,
            self.requirements,
            self.selection,
            requirements_reviewed=True,
            selection_reviewed=True,
        ).document

    def review(self) -> SectionContentReview:
        return review_section_content(
            self.profile,
            self.job,
            self.requirements,
            self.selection,
            self.draft,
            self.content,
            requirements_reviewed=True,
            selection_reviewed=True,
            content_selection_reviewed=True,
        )

    def apply(
        self, decisions: SectionContentDecisions | None = None, **kwargs: Any
    ) -> SectionContentDecisionResult:
        flags = {
            "requirements_reviewed": True,
            "selection_reviewed": True,
            "content_selection_reviewed": True,
            "decisions_confirmed": True,
            **kwargs,
        }
        return apply_section_content_decisions(
            self.profile,
            self.job,
            self.requirements,
            self.selection,
            self.draft,
            self.content,
            decisions if decisions is not None else decisions_for(self.review()),
            **flags,
        )

    def assemble(self, **kwargs: Any) -> AssemblyResult:
        fields = MetadataSelection.model_validate(
            {
                "schema_version": 1,
                "person_fields": ("name",),
                "entries": tuple(
                    {"entry_id": e.entry_id, "fields": ("title",)}
                    for s in self.draft.sections
                    for e in s.entries
                ),
            }
        )
        metadata = review_metadata(
            self.profile,
            self.job,
            self.requirements,
            self.selection,
            self.draft,
            fields,
            requirements_reviewed=True,
            selection_reviewed=True,
            metadata_selection_reviewed=True,
        )
        doc = metadata.document
        wording = metadata.wording_review
        bullet = parse_review_decisions(
            json.dumps(
                {
                    "schema_version": 3,
                    "review_version": wording.review_version,
                    "plan_sha256": doc.plan_sha256,
                    "document_sha256": wording.document_sha256,
                    "findings_sha256": wording.findings_sha256,
                    "fragments_sha256": wording.fragments_sha256,
                    "bullets": [
                        {
                            "bullet_id": b.bullet_id,
                            "decision": "approve",
                            "reason": "Synthetic gate assertion.",
                            "acknowledged_finding_ids": [],
                            "fragment_decisions": [],
                        }
                        for b in wording.bullets
                    ],
                }
            )
        )
        meta = parse_metadata_decisions(
            json.dumps(
                {
                    "schema_version": 1,
                    "decision_version": "metadata-field-decisions-v1",
                    "metadata_version": doc.metadata_version,
                    "plan_sha256": doc.plan_sha256,
                    "wording_document_sha256": doc.wording_document_sha256,
                    "metadata_selection_sha256": doc.metadata_selection_sha256,
                    "metadata_document_sha256": metadata.document_sha256,
                    "fields": [
                        {
                            "source_ref": f.source_ref,
                            "decision": "approve",
                            "reason": "Synthetic gate assertion.",
                        }
                        for f in doc.fields
                    ],
                }
            )
        )
        flags = {
            "requirements_reviewed": True,
            "selection_reviewed": True,
            "metadata_selection_reviewed": True,
            "bullet_decisions": bullet,
            "metadata_decisions": meta,
            "bullet_decisions_confirmed": True,
            "metadata_decisions_confirmed": True,
            "content_selection": self.content,
            "content_selection_reviewed": True,
            "content_decisions": decisions_for(self.review()),
            "content_decisions_confirmed": True,
            **kwargs,
        }
        return assemble_resume(
            self.profile, self.job, self.requirements, self.selection, self.draft, fields, **flags
        )


@pytest.fixture
def decision_inputs(
    sample_data: dict[str, Any], job_text: str, job_payload: dict[str, Any]
) -> DecisionInputs:
    sample_data["resume_preferences"]["min_bullets_per_entry"] = 0
    profile = UserProfile.model_validate(sample_data)
    job, requirements = JobDocument(job_text), JobRequirements.model_validate(job_payload)
    selection = PlanSelection.model_validate(
        {
            "schema_version": 1,
            "include_sections": ["skills", "coursework"],
            "entries": [
                {"entry_id": "edu_example", "accomplishment_ids": []},
                {"entry_id": "exp_example", "accomplishment_ids": ["acc_api"]},
                {"entry_id": "proj_queue", "accomplishment_ids": ["acc_queue"]},
            ],
        }
    )
    draft = review_resume(
        profile, job, requirements, selection, requirements_reviewed=True, selection_reviewed=True
    ).document
    content = parse_section_content_selection(
        json.dumps(
            {
                "schema_version": 1,
                "skills": [
                    {
                        "category": "languages",
                        "source_index": 0,
                        "expected_text": "Python",
                        "accomplishment_ids": ["acc_api"],
                    }
                ],
                "coursework": [
                    {"source_index": 1, "expected_text": "Databases", "accomplishment_ids": []}
                ],
            }
        )
    )
    return DecisionInputs(profile, job, requirements, selection, draft, content)


def test_scoped_attestations_preserve_pending_sources_and_observations(
    decision_inputs: DecisionInputs,
) -> None:
    inputs = decision_inputs
    before = inputs.profile.model_dump_json(), inputs.draft.model_dump_json()
    with patch("socket.socket", side_effect=AssertionError("Offline")):
        result = inputs.apply()
    assert result.status == "section_content_approved_by_user"
    assert result.scope == "selected_section_content_only" and not result.rendering_authorized
    assert all(
        i.review_status == "approved_by_user" and i.context_review_complete for i in result.items
    )
    assert result.items[0].source_passages and result.items[1].source_passages == ()
    assert result.review.findings and all(
        i.review_status == "pending_review"
        for s in result.review.document.sections
        for i in s.items
    )
    assert before == (inputs.profile.model_dump_json(), inputs.draft.model_dump_json())
    assert result == inputs.apply()
    with pytest.raises(ResumeError):
        parse_section_content_decisions(result.model_dump_json())


@pytest.mark.parametrize(
    "mode",
    [
        "missing",
        "partial",
        "reject",
        "no_passage",
        "no_ack",
        "not_used",
        "uncertain",
        "needs_revision",
        "empty_skill_context",
        "empty_section",
        "empty_all",
        "plan_conflict",
    ],
)
def test_unresolved_contexts_rejections_and_empty_sets_never_pass(
    decision_inputs: DecisionInputs, mode: str
) -> None:
    inputs = decision_inputs
    if mode in ("empty_skill_context", "empty_section", "empty_all"):
        data = inputs.content.model_dump(mode="json")
        if mode == "empty_skill_context":
            data["skills"][0]["accomplishment_ids"] = []
        else:
            data["skills"] = []
            if mode == "empty_all":
                data["coursework"] = []
        inputs.content = parse_section_content_selection(json.dumps(data))
    elif mode == "plan_conflict":
        inputs.profile.resume_preferences.min_bullets_per_entry = 1
        inputs.reseed()
    data = decisions_for(inputs.review()).model_dump(mode="json")
    if mode == "missing":
        data["items"] = []
    elif mode == "partial":
        data["items"] = data["items"][:1]
    elif mode == "reject":
        data["items"][0]["decision"] = "reject"
    elif mode == "no_passage":
        data["items"][0]["source_passages"] = []
    elif mode == "no_ack":
        data["items"][0]["acknowledged_findings"] = []
    elif mode in ("not_used", "uncertain", "needs_revision"):
        data["items"][0]["context_disposition"] = mode
    result = inputs.apply(parse_section_content_decisions(json.dumps(data)))
    assert result.status == {"reject": "has_rejections", "plan_conflict": "blocked_by_plan"}.get(
        mode, "needs_review"
    )
    assert not result.rendering_authorized
    if mode == "no_passage":
        assert result.items[0].unreviewed_accomplishment_ids == ("acc_api",)
    if mode == "reject":
        assert result.review.document.sections[0].items[0].text == "Python"


@pytest.mark.parametrize(
    "field",
    [
        "plan_sha256",
        "wording_document_sha256",
        "content_selection_sha256",
        "content_document_sha256",
    ],
)
def test_each_snapshot_binding_is_required(decision_inputs: DecisionInputs, field: str) -> None:
    choices = decisions_for(decision_inputs.review()).model_copy(update={field: "0" * 64})
    with pytest.raises(ResumeError, match="different source snapshot"):
        decision_inputs.apply(choices)


@pytest.mark.parametrize(
    "mode",
    [
        "unknown_ref",
        "unknown_passage",
        "wrong_item_finding",
        "wrong_span",
        "span_end",
        "span_order",
        "blank_span",
        "skill_as_course",
        "course_as_skill",
    ],
)
def test_cross_item_and_invalid_review_records_fail_safely(
    decision_inputs: DecisionInputs, mode: str
) -> None:
    data = decisions_for(decision_inputs.review()).model_dump(mode="json")
    item = data["items"][0]
    if mode == "unknown_ref":
        item["source_ref"] = "skills.private_unknown.0"
    elif mode == "unknown_passage":
        item["source_passages"][0]["accomplishment_id"] = "acc_private_unknown"
    elif mode == "wrong_item_finding":
        item["acknowledged_findings"] = data["items"][1]["acknowledged_findings"]
    elif mode == "wrong_span":
        item["source_passages"][0]["source_span"]["text"] = "private-wrong-text"
    elif mode == "span_end":
        item["source_passages"][0]["source_span"]["end"] += 1
    elif mode == "span_order":
        item["source_passages"][0]["source_span"]["start"] = item["source_passages"][0][
            "source_span"
        ]["end"]
    elif mode == "blank_span":
        item["source_passages"][0]["source_span"]["text"] = " "
    elif mode == "skill_as_course":
        item["context_disposition"] = "recorded_course_name_only"
    else:
        data["items"][1]["context_disposition"] = "cited_usage_reviewed"
    with pytest.raises(ResumeError) as error:
        decision_inputs.apply(parse_section_content_decisions(json.dumps(data)))
    assert "private-" not in str(error.value) and "private_unknown" not in str(error.value)


@pytest.mark.parametrize(
    "mode",
    [
        "bool_schema",
        "extra",
        "blank_reason",
        "long_reason",
        "duplicate_item",
        "duplicate_passage",
        "duplicate_ack",
        "wrong_policy",
        "wrong_disposition",
        "new_facts",
        "too_many_items",
        "too_many_passages",
        "too_many_acks",
    ],
)
def test_strict_decision_schema_rejects_shortcuts(
    decision_inputs: DecisionInputs, mode: str
) -> None:
    data = decisions_for(decision_inputs.review()).model_dump(mode="json")
    item = data["items"][0]
    if mode == "bool_schema":
        data["schema_version"] = True
    elif mode == "extra":
        data["private-extra"] = "private-value"
    elif mode == "blank_reason":
        item["reason"] = " \t"
    elif mode == "long_reason":
        item["reason"] = "x" * 8193
    elif mode == "duplicate_item":
        data["items"].append(item)
    elif mode == "duplicate_passage":
        item["source_passages"] *= 2
    elif mode == "duplicate_ack":
        item["acknowledged_findings"] *= 2
    elif mode == "wrong_policy":
        data["decision_version"] = "private-policy"
    elif mode == "wrong_disposition":
        item["context_disposition"] = "verified_expert"
    elif mode == "new_facts":
        item["proficiency"] = "expert"
    elif mode == "too_many_items":
        data["items"] = [{**item, "source_ref": f"private.{i}"} for i in range(513)]
    elif mode == "too_many_passages":
        item["source_passages"] *= 33
    else:
        item["acknowledged_findings"] *= 35
    with pytest.raises(ResumeError):
        parse_section_content_decisions(json.dumps(data))


@pytest.mark.parametrize(
    "gate",
    [
        "requirements_reviewed",
        "selection_reviewed",
        "content_selection_reviewed",
        "decisions_confirmed",
    ],
)
@pytest.mark.parametrize("value", [False, None, 1, "true"])
def test_four_exact_gates_precede_inspection(
    decision_inputs: DecisionInputs, gate: str, value: Any
) -> None:
    choices = decisions_for(decision_inputs.review())
    with (
        patch(
            "resumeforge.resume.content_decisions.review_section_content",
            side_effect=AssertionError("No inspection"),
        ),
        pytest.raises(ResumeError, match="Explicitly confirm"),
    ):
        decision_inputs.apply(choices, **{gate: value})


def test_api_bounds_loader_and_policy_revalidation(
    decision_inputs: DecisionInputs, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    choices = decisions_for(decision_inputs.review())
    path = tmp_path / "decisions.json"
    path.write_text("\ufeff" + choices.model_dump_json())
    assert load_section_content_decisions(path) == choices
    with pytest.raises(ResumeError, match="Invalid section content decisions"):
        decision_inputs.apply(choices.model_copy(update={"items": "private-invalid"}))
    monkeypatch.setattr("resumeforge.resume.content_decisions.MAX_INPUT_BYTES", 1)
    with pytest.raises(ResumeError, match="input byte limit"):
        decision_inputs.apply(choices)
    monkeypatch.setattr(
        "resumeforge.resume.content_decisions.MAX_INPUT_BYTES",
        len(choices.model_dump_json().encode()),
    )
    with pytest.raises(ResumeError, match="output byte limit"):
        decision_inputs.apply(choices)


def test_future_decision_and_inspection_policies_fail(
    decision_inputs: DecisionInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    choices = decisions_for(decision_inputs.review())
    monkeypatch.setattr(
        "resumeforge.resume.content_decisions.CONTENT_DECISION_VERSION", "future-policy"
    )
    with pytest.raises(ResumeError, match="different decision policy"):
        decision_inputs.apply(choices)
    monkeypatch.setattr(
        "resumeforge.resume.content_decisions.CONTENT_DECISION_VERSION", choices.decision_version
    )
    review = decision_inputs.review()
    future = review.model_copy(
        update={
            "document": review.document.model_copy(
                update={"section_content_version": "future-policy"}
            )
        }
    )
    with (
        patch("resumeforge.resume.content_decisions.review_section_content", return_value=future),
        pytest.raises(ResumeError, match="different inspection policy"),
    ):
        decision_inputs.apply(choices)


def test_assembly_requires_three_independent_scopes_and_preserves_pending_content(
    decision_inputs: DecisionInputs,
) -> None:
    result = decision_inputs.assemble()
    assert result.status == "components_reviewed" and result.issues == ()
    assert (
        result.document.schema_version == 2
        and result.readiness_version == "structured-resume-readiness-v2"
    )
    assert result.document.assembly_version == "structured-resume-assembly-v2"
    assert result.content_attestations is not None
    assert result.content_attestations.status == "section_content_approved_by_user"
    assert result.section_content_findings
    assert [s.items[0].text for s in result.document.sections if s.items] == ["Python", "Databases"]
    assert all(
        i.review_status == "pending_review" for s in result.document.sections for i in s.items
    )
    assert not result.rendering_authorized
    for scope in ("content", "bullet", "metadata"):
        pending = decision_inputs.assemble(
            **{scope + "_decisions": None, scope + "_decisions_confirmed": False}
        )
        assert pending.status == "needs_review"
        assert any(i.code == scope + "_decision_pending" for i in pending.issues)
        assert pending.document == result.document


@pytest.mark.parametrize("mode", ["rejected", "pending", "blocked", "empty", "no_selection"])
def test_assembly_cannot_silently_omit_unresolved_content(
    decision_inputs: DecisionInputs, mode: str
) -> None:
    inputs = decision_inputs
    if mode == "blocked":
        inputs.profile.resume_preferences.min_bullets_per_entry = 1
        inputs.reseed()
    elif mode == "empty":
        inputs.content = parse_section_content_selection(
            '{"schema_version":1,"skills":[],"coursework":[]}'
        )
    choices = decisions_for(inputs.review()).model_dump(mode="json")
    if mode in ("rejected", "pending"):
        choices["items"][0]["decision" if mode == "rejected" else "context_disposition"] = (
            "reject" if mode == "rejected" else "uncertain"
        )
    kwargs: dict[str, Any] = {
        "content_decisions": parse_section_content_decisions(json.dumps(choices))
    }
    if mode == "no_selection":
        kwargs = {
            "content_selection": None,
            "content_selection_reviewed": False,
            "content_decisions": None,
            "content_decisions_confirmed": False,
        }
    result = inputs.assemble(**kwargs)
    assert result.status == ("blocked_by_plan" if mode == "blocked" else "needs_review")
    code = {
        "rejected": "content_decision_rejected",
        "pending": "content_decision_pending",
        "blocked": "content_decision_blocked",
        "empty": "section_content_empty",
        "no_selection": "unscoped_section_unresolved",
    }[mode]
    assert any(i.code == code for i in result.issues)
    if mode == "rejected":
        assert result.document.sections[-2].items[0].text == "Python"


@pytest.mark.parametrize("value", [False, None, 1, "true"])
def test_assembly_content_selection_needs_exact_review(
    decision_inputs: DecisionInputs, value: Any
) -> None:
    with pytest.raises(ResumeError, match="reviewed content selection"):
        decision_inputs.assemble(content_selection_reviewed=value)


def test_assembly_missing_selection_and_changed_reviews_fail(
    decision_inputs: DecisionInputs,
) -> None:
    with pytest.raises(ResumeError, match="reviewed content selection"):
        decision_inputs.assemble(content_selection=None, content_selection_reviewed=False)
    choices = decisions_for(decision_inputs.review()).model_copy(
        update={"content_document_sha256": "0" * 64}
    )
    with pytest.raises(ResumeError, match="different source snapshot"):
        decision_inputs.assemble(content_decisions=choices)
    applied = decision_inputs.apply()
    changed = applied.model_copy(
        update={
            "review": applied.review.model_copy(
                update={
                    "wording_review": applied.review.wording_review.model_copy(
                        update={"warnings": ()}
                    )
                }
            )
        }
    )
    with (
        patch("resumeforge.resume.assembly.apply_section_content_decisions", return_value=changed),
        pytest.raises(ResumeError, match="changed during review"),
    ):
        decision_inputs.assemble()


@pytest.mark.parametrize("change", ["profile", "wording", "selection", "citations"])
def test_decisions_do_not_transfer_after_edits(
    decision_inputs: DecisionInputs, change: str
) -> None:
    inputs = decision_inputs
    choices = decisions_for(inputs.review())
    if change == "profile":
        inputs.profile.person.location = "Changed source model"
        inputs.reseed()
    elif change == "selection":
        inputs.selection.max_total_bullets = 3
        inputs.reseed()
    elif change == "citations":
        data = inputs.content.model_dump(mode="json")
        data["skills"][0]["accomplishment_ids"] = ["acc_queue"]
        inputs.content = parse_section_content_selection(json.dumps(data))
    else:
        data = inputs.draft.model_dump(mode="json")
        data["sections"][1]["entries"][0]["bullets"][0]["text"] += " Edited."
        inputs.draft = ResumeDocument.model_validate_json(json.dumps(data))
    with pytest.raises(ResumeError, match="different source snapshot"):
        inputs.apply(choices)


def test_all_cited_passages_are_required_and_source_ordered(
    decision_inputs: DecisionInputs,
) -> None:
    inputs = decision_inputs
    data = inputs.content.model_dump(mode="json")
    data["skills"][0]["accomplishment_ids"] = ["acc_queue", "acc_api"]
    data["coursework"][0]["accomplishment_ids"] = ["acc_api"]
    inputs.content = parse_section_content_selection(json.dumps(data))
    choices = decisions_for(inputs.review()).model_dump(mode="json")
    choices["items"].reverse()
    choices["items"][1]["source_passages"].reverse()
    result = inputs.apply(parse_section_content_decisions(json.dumps(choices)))
    assert result.status == "section_content_approved_by_user"
    assert [p.accomplishment_id for p in result.items[0].source_passages] == [
        "acc_queue",
        "acc_api",
    ]
    choices["items"][0]["source_passages"] = []
    pending = inputs.apply(parse_section_content_decisions(json.dumps(choices)))
    assert pending.items[1].review_status == "pending_review"
    assert pending.items[1].unreviewed_accomplishment_ids == ("acc_api",)


def test_unicode_spans_and_rejection_survive_plan_conflicts(
    decision_inputs: DecisionInputs,
) -> None:
    inputs = decision_inputs
    inputs.profile.accomplishments[0].statement = "Évaluated Python tests under supervision."
    inputs.profile.resume_preferences.min_bullets_per_entry = 1
    inputs.reseed()
    choices = decisions_for(inputs.review()).model_dump(mode="json")
    choices["items"][0]["decision"] = "reject"
    result = inputs.apply(parse_section_content_decisions(json.dumps(choices)))
    assert result.status == "blocked_by_plan"
    assert result.items[0].review_status == "rejected_by_user"
    assert result.items[1].review_status == "blocked_by_plan"
    assert result.items[0].source_passages[0].source_span.text.startswith("É")


def test_no_default_confirmation_or_implicit_draft(decision_inputs: DecisionInputs) -> None:
    inputs = decision_inputs
    choices = decisions_for(inputs.review())
    with pytest.raises(ResumeError, match="Explicitly confirm"):
        apply_section_content_decisions(
            inputs.profile,
            inputs.job,
            inputs.requirements,
            inputs.selection,
            inputs.draft,
            inputs.content,
            choices,
        )
    inputs.draft = None  # type: ignore[assignment]
    with pytest.raises(ResumeError, match="explicit wording draft"):
        inputs.apply(choices)


@pytest.mark.parametrize(
    "text",
    [
        "private-invalid",
        '{"items":[],"items":[]}',
        '{"schema_version":NaN}',
        "[" * 40 + "0" + "]" * 40,
        "\ud800",
        "x" * 1_048_577,
    ],
)
def test_malformed_decisions_are_bounded_and_safe(text: str) -> None:
    with pytest.raises(ResumeError) as error:
        parse_section_content_decisions(text)
    assert "private-" not in str(error.value)


def test_empty_selection_without_planned_sections_stays_unresolved(
    decision_inputs: DecisionInputs,
) -> None:
    inputs = decision_inputs
    inputs.selection.include_sections = []
    inputs.content = parse_section_content_selection(
        '{"schema_version":1,"skills":[],"coursework":[]}'
    )
    inputs.reseed()
    result = inputs.assemble()
    assert result.status == "needs_review"
    assert any(i.code == "section_content_empty" for i in result.issues)


def test_inspection_only_assembly_rejects_inconsistent_snapshot(
    decision_inputs: DecisionInputs,
) -> None:
    review = decision_inputs.review()
    changed = review.model_copy(
        update={"wording_review": review.wording_review.model_copy(update={"warnings": ()})}
    )
    with (
        patch("resumeforge.resume.assembly.review_section_content", return_value=changed),
        pytest.raises(ResumeError, match="changed during review"),
    ):
        decision_inputs.assemble(content_decisions=None, content_decisions_confirmed=False)
