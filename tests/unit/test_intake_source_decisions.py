"""Exact new-answer attestations never write profiles or grant evidence/claim eligibility."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from resumeforge.inputs import InputError
from resumeforge.jobs import JobDocument, JobRequirements
from resumeforge.planning import PlanSelection
from resumeforge.profile import UserProfile
from resumeforge.resume import (
    IntakeSourceDecisionResult,
    IntakeSourceDecisions,
    ResumeDocument,
    ResumeError,
    SectionContentSelection,
    SourceIntakeAnswers,
    SourceIntakeReview,
    apply_intake_source_decisions,
    load_intake_source_decisions,
    parse_intake_source_decisions,
    parse_resume_document,
    parse_section_content_decisions,
    parse_source_intake_answers,
    review_resume,
    review_source_intake,
)


@dataclass
class Inputs:
    profile: UserProfile
    job: JobDocument
    requirements: JobRequirements
    selection: PlanSelection
    draft: ResumeDocument
    content: SectionContentSelection
    answers: SourceIntakeAnswers

    def review(self) -> SourceIntakeReview:
        return review_source_intake(
            self.profile,
            self.job,
            self.requirements,
            self.selection,
            self.draft,
            self.content,
            answers=self.answers,
            requirements_reviewed=True,
            selection_reviewed=True,
            content_selection_reviewed=True,
            answers_confirmed=True,
        )

    def decisions(self) -> IntakeSourceDecisions:
        review = self.review()
        data = review.answer_template.model_dump(mode="json", exclude={"answers"})
        data.update(
            decision_version="intake-source-decisions-v1",
            answers_model_sha256=review.answers_model_sha256,
            responses=[
                {
                    "source_ref": r.source_ref,
                    "question_index": r.question_index,
                    "answer_sha256": r.answer_sha256,
                    "decision": "accept_as_source",
                    "reason": "Fictional user reviewed the entire exact statement and qualifiers.",
                    "acknowledged_findings": [
                        f.model_dump(mode="json")
                        for f in review.findings
                        if f.source_ref == r.source_ref and f.question_index == r.question_index
                    ],
                }
                for r in review.responses
                if r.response_received
            ],
        )
        return parse_intake_source_decisions(json.dumps(data))

    def apply(
        self, decisions: IntakeSourceDecisions | None = None, **flags: Any
    ) -> IntakeSourceDecisionResult:
        choices = decisions if decisions is not None else self.decisions()
        return apply_intake_source_decisions(
            self.profile,
            self.job,
            self.requirements,
            self.selection,
            self.draft,
            self.content,
            self.answers,
            choices,
            **{
                "requirements_reviewed": True,
                "selection_reviewed": True,
                "content_selection_reviewed": True,
                "answers_confirmed": True,
                "decisions_confirmed": True,
                **flags,
            },
        )


@pytest.fixture
def inputs(sample_data: dict[str, Any], job_text: str, job_payload: dict[str, Any]) -> Inputs:
    sample_data["resume_preferences"]["min_bullets_per_entry"] = 0
    profile = UserProfile.model_validate(sample_data)
    job, requirements = JobDocument(job_text), JobRequirements.model_validate(job_payload)
    selection = PlanSelection.model_validate_json(
        json.dumps(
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
    )
    draft = review_resume(
        profile, job, requirements, selection, requirements_reviewed=True, selection_reviewed=True
    ).document
    content = SectionContentSelection.model_validate_json(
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
    pending = review_source_intake(
        profile,
        job,
        requirements,
        selection,
        draft,
        content,
        requirements_reviewed=True,
        selection_reviewed=True,
        content_selection_reviewed=True,
    )
    data = pending.answer_template.model_dump(mode="json")
    for answer in data["answers"]:
        answer.update(
            disposition="answered",
            text="  Évaluated a class prototype, supervised; unsure of impact.\nNot production.  ",
        )
    return Inputs(
        profile,
        job,
        requirements,
        selection,
        draft,
        content,
        parse_source_intake_answers(json.dumps(data)),
    )


def test_acceptance_is_separate_unsigned_source_review_not_fact_promotion(inputs: Inputs) -> None:
    before = (
        inputs.profile.model_dump_json(),
        inputs.draft.model_dump_json(),
        inputs.answers.model_dump_json(),
    )
    inspection = inputs.review()
    with patch("socket.socket", side_effect=AssertionError("Offline")):
        result = inputs.apply()
    assert result.status == "source_statements_reviewed_by_user"
    assert result.scope == "intake_source_statements_only"
    assert not result.profile_write_authorized and not result.claim_use_authorized
    assert not result.rendering_authorized
    assert result.review == inspection
    assert all(r.review_status == "accepted_as_source_by_user" for r in result.responses)
    assert all(
        not r.verified and r.review_status == "pending_source_review"
        for r in result.review.responses
    )
    assert all(a.disposition is a.text is None for a in result.review.answer_template.answers)
    assert result.decisions_model_sha256 and result == inputs.apply()
    assert "alex@example.com" not in result.model_dump_json()
    assert before == (
        inputs.profile.model_dump_json(),
        inputs.draft.model_dump_json(),
        inputs.answers.model_dump_json(),
    )
    with pytest.raises(ValidationError):
        result.claim_use_authorized = False
    with pytest.raises(ValidationError):
        IntakeSourceDecisionResult.model_validate(
            {**result.model_dump(), "profile_write_authorized": True}
        )


@pytest.mark.parametrize("choice", ["reject", "needs_revision"])
def test_rejections_and_revision_keep_exact_answers_and_reasons(
    inputs: Inputs, choice: str
) -> None:
    data = inputs.decisions().model_dump(mode="json")
    data["responses"][0].update(
        decision=choice, reason="  Preserve supervision and nonproduction scope.  "
    )
    result = inputs.apply(parse_intake_source_decisions(json.dumps(data)))
    assert result.status == ("has_rejections" if choice == "reject" else "needs_review")
    assert result.responses[0].review_status == (
        "rejected_by_user" if choice == "reject" else "needs_revision"
    )
    assert result.responses[0].reason == data["responses"][0]["reason"]
    assert result.review == inputs.review()


@pytest.mark.parametrize("disposition", ["uncertain", "not_applicable", "declined"])
@pytest.mark.parametrize("acknowledged", [False, True])
@pytest.mark.parametrize(
    "text", [None, "Private fictional uncertainty or non-use; never infer absence."]
)
def test_nonanswers_cannot_be_accepted_even_when_acknowledged(
    inputs: Inputs, disposition: str, acknowledged: bool, text: str | None
) -> None:
    data = inputs.answers.model_dump(mode="json")
    data["answers"][0].update(disposition=disposition, text=text)
    inputs.answers = parse_source_intake_answers(json.dumps(data))
    choices = inputs.decisions().model_dump(mode="json")
    if not acknowledged:
        choices["responses"][0]["acknowledged_findings"] = []
    result = inputs.apply(parse_intake_source_decisions(json.dumps(choices)))
    assert result.status == "needs_review"
    response = result.responses[0]
    assert response.review_status == "pending_source_review"
    assert bool(response.unacknowledged_findings) is not acknowledged
    assert bool(response.acknowledged_findings) is acknowledged
    assert result.review.responses[0].text == text and not result.review.responses[0].verified


@pytest.mark.parametrize(
    "mode",
    ["missing_decisions", "empty_decisions", "missing_answer", "empty_answers", "empty_questions"],
)
def test_missing_and_empty_reviews_never_pass(inputs: Inputs, mode: str) -> None:
    if mode == "empty_questions":
        inputs.content = SectionContentSelection.model_validate_json(
            '{"schema_version":1,"skills":[],"coursework":[]}'
        )
        pending = review_source_intake(
            inputs.profile,
            inputs.job,
            inputs.requirements,
            inputs.selection,
            inputs.draft,
            inputs.content,
            requirements_reviewed=True,
            selection_reviewed=True,
            content_selection_reviewed=True,
        )
        inputs.answers = parse_source_intake_answers(pending.answer_template.model_dump_json())
    elif mode in ("missing_answer", "empty_answers"):
        data = inputs.answers.model_dump(mode="json")
        data["answers"] = data["answers"][:1] if mode == "missing_answer" else []
        inputs.answers = parse_source_intake_answers(json.dumps(data))
    data = inputs.decisions().model_dump(mode="json")
    if mode == "missing_decisions":
        data["responses"] = data["responses"][:1]
    elif mode == "empty_decisions":
        data["responses"] = []
    result = inputs.apply(parse_intake_source_decisions(json.dumps(data)))
    assert result.status == "needs_review"
    assert result.review == inputs.review()


def test_conflicts_block_acceptance_but_preserve_rejections_and_revision(inputs: Inputs) -> None:
    inputs.selection.max_total_bullets = 1
    inputs.draft = review_resume(
        inputs.profile,
        inputs.job,
        inputs.requirements,
        inputs.selection,
        requirements_reviewed=True,
        selection_reviewed=True,
    ).document
    pending = review_source_intake(
        inputs.profile,
        inputs.job,
        inputs.requirements,
        inputs.selection,
        inputs.draft,
        inputs.content,
        requirements_reviewed=True,
        selection_reviewed=True,
        content_selection_reviewed=True,
    )
    data = pending.answer_template.model_dump(mode="json")
    data["answers"] = [a.model_dump(mode="json") for a in inputs.answers.answers]
    inputs.answers = parse_source_intake_answers(json.dumps(data))
    data = inputs.decisions().model_dump(mode="json")
    data["responses"][0]["decision"] = "reject"
    data["responses"][1]["decision"] = "needs_revision"
    result = inputs.apply(parse_intake_source_decisions(json.dumps(data)))
    assert result.status == "blocked_by_plan"
    assert [r.review_status for r in result.responses] == [
        "rejected_by_user",
        "needs_revision",
        "blocked_by_plan",
        "blocked_by_plan",
    ]


@pytest.mark.parametrize(
    "field",
    [
        "plan_sha256",
        "wording_document_sha256",
        "content_selection_sha256",
        "content_document_sha256",
        "answers_model_sha256",
    ],
)
def test_every_root_snapshot_is_checked(inputs: Inputs, field: str) -> None:
    choices = inputs.decisions().model_copy(update={field: "0" * 64})
    with pytest.raises(ResumeError, match="different source or answer snapshots"):
        inputs.apply(choices)


def test_edited_answers_and_reordered_answer_bundle_invalidate_old_choices(inputs: Inputs) -> None:
    choices = inputs.decisions()
    data = inputs.answers.model_dump(mode="json")
    data["answers"][0]["text"] += " Changed context."
    inputs.answers = parse_source_intake_answers(json.dumps(data))
    with pytest.raises(ResumeError, match="different source or answer snapshots"):
        inputs.apply(choices)
    choices = inputs.decisions()
    inputs.answers = inputs.answers.model_copy(
        update={"answers": tuple(reversed(inputs.answers.answers))}
    )
    with pytest.raises(ResumeError, match="different source or answer snapshots"):
        inputs.apply(choices)


def test_decision_order_does_not_reorder_current_questions(inputs: Inputs) -> None:
    choices = inputs.decisions()
    original = inputs.apply(choices)
    reordered = inputs.apply(
        choices.model_copy(update={"responses": tuple(reversed(choices.responses))})
    )
    assert original.responses == reordered.responses
    assert original.decisions_model_sha256 != reordered.decisions_model_sha256


@pytest.mark.parametrize(
    "mode", ["unknown_ref", "wrong_answer", "missing_answer", "cross_question_finding"]
)
def test_copied_root_bindings_cannot_authorize_invalid_question_records(
    inputs: Inputs, mode: str
) -> None:
    data = inputs.decisions().model_dump(mode="json")
    response = data["responses"][0]
    if mode == "unknown_ref":
        response["source_ref"] = "skills.private_unknown.0"
    elif mode == "wrong_answer":
        response["answer_sha256"] = data["responses"][1]["answer_sha256"]
    elif mode == "missing_answer":
        answer_data = inputs.answers.model_dump(mode="json")
        answer_data["answers"] = answer_data["answers"][1:]
        inputs.answers = parse_source_intake_answers(json.dumps(answer_data))
        data["answers_model_sha256"] = inputs.review().answers_model_sha256
    else:
        response["acknowledged_findings"] = [
            {"code": "question_unanswered", "source_ref": "private_unknown", "question_index": 1}
        ]
    with pytest.raises(ResumeError) as error:
        inputs.apply(parse_intake_source_decisions(json.dumps(data)))
    assert "private_unknown" not in str(error.value)


@pytest.mark.parametrize(
    "gate",
    [
        "requirements_reviewed",
        "selection_reviewed",
        "content_selection_reviewed",
        "answers_confirmed",
        "decisions_confirmed",
    ],
)
@pytest.mark.parametrize("value", [False, None, 1, "true"])
def test_five_exact_gates_precede_all_inspection(inputs: Inputs, gate: str, value: Any) -> None:
    choices = inputs.decisions()
    with (
        patch(
            "resumeforge.resume.intake_decisions.review_source_intake",
            side_effect=AssertionError("No inspection"),
        ),
        pytest.raises(ResumeError, match="Explicitly confirm"),
    ):
        inputs.apply(choices, **{gate: value})


@pytest.mark.parametrize(
    "mode",
    [
        "duplicate",
        "extra",
        "verified",
        "replacement",
        "bool_index",
        "bad_index",
        "blank_reason",
        "long_reason",
        "null_choice",
        "bad_hash",
        "old_policy",
        "too_many",
        "extra_findings",
    ],
)
def test_strict_decision_schema_rejects_invalid_self_approval(inputs: Inputs, mode: str) -> None:
    data = inputs.decisions().model_dump(mode="json")
    response = data["responses"][0]
    if mode == "duplicate":
        data["responses"].append(response)
    elif mode == "extra":
        data["private-extra"] = "private-value"
    elif mode == "verified":
        response["verified"] = True
    elif mode == "replacement":
        response["text"] = "private-new-fact"
    elif mode == "bool_index":
        response["question_index"] = True
    elif mode == "bad_index":
        response["question_index"] = 2
    elif mode == "blank_reason":
        response["reason"] = " \t"
    elif mode == "long_reason":
        response["reason"] = "x" * 8193
    elif mode == "null_choice":
        response["decision"] = None
    elif mode == "bad_hash":
        response["answer_sha256"] = "private-invalid"
    elif mode == "old_policy":
        data["decision_version"] = "intake-source-decisions-v0"
    elif mode == "too_many":
        data["responses"] = [{**response, "source_ref": f"skills.other.{i}"} for i in range(1025)]
    else:
        response["acknowledged_findings"] = [{"code": "no_selected_questions"}] * 2
    with pytest.raises(ResumeError) as error:
        parse_intake_source_decisions(json.dumps(data))
    assert "private-" not in str(error.value)


def test_api_revalidation_limits_policy_and_no_implicit_answers(
    inputs: Inputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    choices = inputs.decisions()
    with pytest.raises(ResumeError, match="Invalid intake source decisions"):
        inputs.apply(choices.model_copy(update={"responses": "private-invalid"}))
    monkeypatch.setattr(
        "resumeforge.resume.intake_decisions.INTAKE_DECISION_VERSION", "future-policy"
    )
    with pytest.raises(ResumeError, match="different decision policy"):
        inputs.apply(choices)
    monkeypatch.setattr(
        "resumeforge.resume.intake_decisions.INTAKE_DECISION_VERSION", choices.decision_version
    )
    monkeypatch.setattr("resumeforge.resume.intake_decisions.MAX_INPUT_BYTES", 1)
    with pytest.raises(ResumeError, match="input byte limit"):
        inputs.apply(choices)
    monkeypatch.setattr(
        "resumeforge.resume.intake_decisions.MAX_INPUT_BYTES",
        len(choices.model_dump_json().encode()),
    )
    with pytest.raises(ResumeError, match="output byte limit"):
        inputs.apply(choices)
    inputs.answers = None  # type: ignore[assignment]
    with pytest.raises(ResumeError, match="explicit submitted answer"):
        inputs.apply(choices)


def test_loaders_and_wrong_envelopes_remain_private(inputs: Inputs, tmp_path: Path) -> None:
    path = tmp_path / "source-decisions.json"
    with pytest.raises(InputError):
        load_intake_source_decisions(path)
    choices = inputs.decisions()
    path.write_text("\ufeff" + choices.model_dump_json())
    assert load_intake_source_decisions(path) == choices
    result = inputs.apply(choices)
    for text in (
        result.model_dump_json(),
        inputs.answers.model_dump_json(),
        '{"responses":[],"responses":[]}',
        '{"x":NaN}',
        "[" * 40 + "0" + "]" * 40,
        "\ud800",
        "x" * 1_048_577,
    ):
        with pytest.raises(ResumeError):
            parse_intake_source_decisions(text)
    for parser in (
        parse_resume_document,
        parse_section_content_decisions,
        parse_source_intake_answers,
    ):
        with pytest.raises(ResumeError):
            parser(choices.model_dump_json())
