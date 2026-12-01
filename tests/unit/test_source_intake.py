"""Guided answers remain pending text, never accomplishments, approvals or profile writes."""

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
    ResumeDocument,
    ResumeError,
    SectionContentSelection,
    SourceIntakeAnswers,
    SourceIntakeReview,
    load_source_intake_answers,
    parse_resume_document,
    parse_section_content_decisions,
    parse_section_content_selection,
    parse_source_intake_answers,
    review_resume,
    review_source_intake,
)


@dataclass
class IntakeInputs:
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

    def review(self, **kwargs: Any) -> SourceIntakeReview:
        flags = {
            "requirements_reviewed": True,
            "selection_reviewed": True,
            "content_selection_reviewed": True,
            **kwargs,
        }
        return review_source_intake(
            self.profile,
            self.job,
            self.requirements,
            self.selection,
            self.draft,
            self.content,
            **flags,
        )

    def answers(
        self,
        *,
        disposition: str = "answered",
        text: str | None = "Fictional pending response, not source truth.",
    ) -> SourceIntakeAnswers:
        data = self.review().answer_template.model_dump(mode="json")
        for answer in data["answers"]:
            answer.update(disposition=disposition, text=text)
        return parse_source_intake_answers(json.dumps(data))


@pytest.fixture
def intake_inputs(
    sample_data: dict[str, Any], job_text: str, job_payload: dict[str, Any]
) -> IntakeInputs:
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
    return IntakeInputs(profile, job, requirements, selection, draft, content)


def test_blank_intake_never_prefills_or_imports_answers(intake_inputs: IntakeInputs) -> None:
    inputs = intake_inputs
    before = inputs.profile.model_dump_json(), inputs.draft.model_dump_json()
    with patch("socket.socket", side_effect=AssertionError("Offline")):
        result = inputs.review()
    assert result.status == "needs_user_answers" and result.answers_model_sha256 is None
    assert result.scope == "selected_content_intake_only"
    assert not result.profile_write_authorized and not result.rendering_authorized
    assert len(result.responses) == len(result.answer_template.answers) == 4
    assert all(a.disposition is a.text is None for a in result.answer_template.answers)
    assert all(
        not r.response_received and not r.verified and r.answer_sha256 is None
        for r in result.responses
    )
    assert all(r.review_status == "pending_source_review" for r in result.responses)
    assert [r.question for r in result.responses] == [
        q for s in result.review.document.sections for i in s.items for q in i.review_questions
    ]
    assert {f.code for f in result.findings} == {"question_unanswered"}
    assert result.review.findings and result.review.wording_review.document == inputs.draft
    assert before == (inputs.profile.model_dump_json(), inputs.draft.model_dump_json())
    assert result == inputs.review()
    assert (
        "alex@example.com" not in result.model_dump_json()
        and "Alex Example" not in result.model_dump_json()
    )
    with pytest.raises(ValidationError):
        result.rendering_authorized = False
    with pytest.raises(ResumeError):
        parse_source_intake_answers(result.answer_template.model_dump_json())
    with pytest.raises(ResumeError):
        parse_source_intake_answers(result.model_dump_json())


def test_answered_text_is_preserved_exactly_and_never_becomes_verified_source(
    intake_inputs: IntakeInputs,
) -> None:
    inputs = intake_inputs
    before = inputs.profile.model_dump_json(), inputs.draft.model_dump_json()
    text = (
        "  Évaluated a prototype in class under supervision; unsure about 99% impact.\n"
        "Do not infer ownership.  "
    )
    choices = inputs.answers(text=text)
    result = inputs.review(answers=choices, answers_confirmed=True)
    assert result.status == "pending_source_review" and result.findings == ()
    assert result.answers_model_sha256 and len(result.answers_model_sha256) == 64
    assert all(r.text == text and not r.verified and r.answer_sha256 for r in result.responses)
    assert len({r.answer_sha256 for r in result.responses}) == 4
    assert all(a.text is a.disposition is None for a in result.answer_template.answers)
    assert all(
        i.review_status == "pending_review"
        for s in result.review.document.sections
        for i in s.items
    )
    assert before == (inputs.profile.model_dump_json(), inputs.draft.model_dump_json())
    assert result == inputs.review(answers=choices, answers_confirmed=True)
    with pytest.raises(ResumeError):
        parse_section_content_decisions(choices.model_dump_json())
    with pytest.raises(ResumeError):
        parse_resume_document(result.model_dump_json())


@pytest.mark.parametrize("disposition", ["uncertain", "not_applicable", "declined"])
@pytest.mark.parametrize(
    "text", [None, "Uncertain or private fictional context; do not infer facts."]
)
def test_explicit_nonanswers_are_pending_not_missing_experience(
    intake_inputs: IntakeInputs, disposition: str, text: str | None
) -> None:
    result = intake_inputs.review(
        answers=intake_inputs.answers(disposition=disposition, text=text), answers_confirmed=True
    )
    assert result.status == "pending_source_review"
    assert {f.code for f in result.findings} == {disposition + "_response"}
    assert all(r.response_received and r.text == text and not r.verified for r in result.responses)
    assert not result.profile_write_authorized and not result.rendering_authorized


@pytest.mark.parametrize("count", [0, 1, 3])
def test_partial_answers_keep_every_original_question_and_missing_binding(
    intake_inputs: IntakeInputs, count: int
) -> None:
    data = intake_inputs.answers().model_dump(mode="json")
    data["answers"] = data["answers"][:count]
    result = intake_inputs.review(
        answers=parse_source_intake_answers(json.dumps(data)), answers_confirmed=True
    )
    assert result.status == "needs_user_answers" and len(result.responses) == 4
    assert sum(r.response_received for r in result.responses) == count
    assert len(result.findings) == 4 - count
    assert all(r.disposition is r.text is r.answer_sha256 is None for r in result.responses[count:])


def test_input_order_does_not_reorder_questions_or_change_individual_provenance(
    intake_inputs: IntakeInputs,
) -> None:
    choices = intake_inputs.answers()
    original = intake_inputs.review(answers=choices, answers_confirmed=True)
    reordered = intake_inputs.review(
        answers=choices.model_copy(update={"answers": tuple(reversed(choices.answers))}),
        answers_confirmed=True,
    )
    assert original.responses == reordered.responses
    assert original.answers_model_sha256 != reordered.answers_model_sha256
    changed = choices.model_dump(mode="json")
    changed["answers"][0]["text"] += " Different pending text."
    updated = intake_inputs.review(
        answers=parse_source_intake_answers(json.dumps(changed)), answers_confirmed=True
    )
    assert original.responses[0].answer_sha256 != updated.responses[0].answer_sha256
    assert original.responses[1:] == updated.responses[1:]


@pytest.mark.parametrize("mode", ["empty", "empty_sections", "plan_conflict"])
def test_empty_and_conflicted_intake_never_pass_by_vacuity(
    intake_inputs: IntakeInputs, mode: str
) -> None:
    inputs = intake_inputs
    if mode != "plan_conflict":
        inputs.content = parse_section_content_selection(
            '{"schema_version":1,"skills":[],"coursework":[]}'
        )
        if mode == "empty":
            inputs.selection.include_sections = []
    else:
        inputs.profile.resume_preferences.min_bullets_per_entry = 1
    inputs.reseed()
    result = inputs.review()
    assert result.status == ("blocked_by_plan" if mode == "plan_conflict" else "needs_user_answers")
    if mode != "plan_conflict":
        assert result.responses == ()
        assert result.answer_template.answers == ()
        assert result.findings[0].code == "no_selected_questions"
        # An empty template may parse as an empty answer bundle but grants no approval.
        empty = parse_source_intake_answers(result.answer_template.model_dump_json())
        assert inputs.review(answers=empty, answers_confirmed=True).status == "needs_user_answers"
    else:
        complete = inputs.review(answers=inputs.answers(), answers_confirmed=True)
        assert complete.status == "blocked_by_plan" and all(
            r.response_received for r in complete.responses
        )


@pytest.mark.parametrize(
    "field",
    [
        "section_content_version",
        "plan_sha256",
        "wording_document_sha256",
        "content_selection_sha256",
        "content_document_sha256",
    ],
)
def test_every_source_question_binding_is_checked(intake_inputs: IntakeInputs, field: str) -> None:
    choices = intake_inputs.answers().model_copy(
        update={field: "future-policy" if field == "section_content_version" else "0" * 64}
    )
    if field == "section_content_version":
        # Even an unchecked constructed model is schema-revalidated before source access.
        match = "Invalid source intake answers"
    else:
        match = "different source or question snapshots"
    with pytest.raises(ResumeError, match=match):
        intake_inputs.review(answers=choices, answers_confirmed=True)


@pytest.mark.parametrize("change", ["profile", "job", "requirements", "plan", "content", "wording"])
def test_old_answers_do_not_transfer_to_changed_snapshots(
    intake_inputs: IntakeInputs, change: str
) -> None:
    inputs = intake_inputs
    choices = inputs.answers()
    if change == "profile":
        inputs.profile.person.location = "Changed private model"
    elif change == "job":
        inputs.job = JobDocument(inputs.job.text + "\nMore job context.")
    elif change == "requirements":
        inputs.requirements.company = None
    elif change == "plan":
        inputs.selection.max_total_bullets = 3
    elif change == "content":
        data = inputs.content.model_dump(mode="json")
        data["skills"][0]["accomplishment_ids"] = ["acc_queue"]
        inputs.content = parse_section_content_selection(json.dumps(data))
    else:
        data = inputs.draft.model_dump(mode="json")
        data["sections"][1]["entries"][0]["bullets"][0]["text"] += " Changed."
        inputs.draft = ResumeDocument.model_validate_json(json.dumps(data))
    if change not in ("content", "wording"):
        inputs.reseed()
    with pytest.raises(ResumeError, match="different source or question snapshots"):
        inputs.review(answers=choices, answers_confirmed=True)


@pytest.mark.parametrize(
    "gate", ["requirements_reviewed", "selection_reviewed", "content_selection_reviewed"]
)
@pytest.mark.parametrize("value", [False, None, 1, "true"])
def test_exact_source_gates_precede_any_inspection(
    intake_inputs: IntakeInputs, gate: str, value: Any
) -> None:
    with (
        patch(
            "resumeforge.resume.intake.review_section_content",
            side_effect=AssertionError("No inspection"),
        ),
        pytest.raises(ResumeError, match="Explicitly confirm"),
    ):
        intake_inputs.review(**{gate: value})


@pytest.mark.parametrize(
    "mode",
    [
        "no_confirmation",
        "confirmation_without_input",
        "integer_true",
        "integer_false",
        "null_false",
    ],
)
def test_answers_need_independent_exact_confirmation(
    intake_inputs: IntakeInputs, mode: str
) -> None:
    kwargs: dict[str, Any] = {
        "answers_confirmed": {
            "no_confirmation": False,
            "confirmation_without_input": True,
            "integer_true": 1,
            "integer_false": 0,
            "null_false": None,
        }[mode]
    }
    if mode in ("no_confirmation", "integer_true"):
        kwargs["answers"] = intake_inputs.answers()
    with (
        patch(
            "resumeforge.resume.intake.review_section_content",
            side_effect=AssertionError("No inspection"),
        ),
        pytest.raises(ResumeError, match="own exact confirmation"),
    ):
        intake_inputs.review(**kwargs)


@pytest.mark.parametrize(
    "mode",
    [
        "duplicate",
        "missing_text",
        "blank_text",
        "long_text",
        "bool_schema",
        "bool_index",
        "bad_index",
        "bad_disposition",
        "unknown_field",
        "self_verified",
        "question_replacement",
        "too_many_answers",
    ],
)
def test_strict_answer_schema_rejects_invalid_or_self_approving_inputs(
    intake_inputs: IntakeInputs, mode: str
) -> None:
    data = intake_inputs.answers().model_dump(mode="json")
    answer = data["answers"][0]
    if mode == "duplicate":
        data["answers"].append(answer)
    elif mode == "missing_text":
        answer["text"] = None
    elif mode == "blank_text":
        answer["text"] = " \t"
    elif mode == "long_text":
        answer["text"] = "x" * 8193
    elif mode == "bool_schema":
        data["schema_version"] = True
    elif mode == "bool_index":
        answer["question_index"] = False
    elif mode == "bad_index":
        answer["question_index"] = 2
    elif mode == "bad_disposition":
        answer["disposition"] = "verified"
    elif mode == "unknown_field":
        data["private-field"] = "private-value"
    elif mode == "self_verified":
        answer["verified"] = True
    elif mode == "question_replacement":
        answer["question"] = "private-instruction"
    else:
        data["answers"] = [{**answer, "source_ref": f"private.{i}"} for i in range(1025)]
    with pytest.raises(ResumeError) as error:
        parse_source_intake_answers(json.dumps(data))
    assert "private-" not in str(error.value)


def test_unknown_source_refs_cannot_be_authorized_by_current_hashes(
    intake_inputs: IntakeInputs,
) -> None:
    data = intake_inputs.answers().model_dump(mode="json")
    data["answers"][0]["source_ref"] = "skills.private_unknown.0"
    with pytest.raises(ResumeError, match="current questions") as error:
        intake_inputs.review(
            answers=parse_source_intake_answers(json.dumps(data)), answers_confirmed=True
        )
    assert "private_unknown" not in str(error.value)


def test_api_byte_bounds_policy_and_output_limits_are_safe(
    intake_inputs: IntakeInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    choices = intake_inputs.answers()
    with pytest.raises(ResumeError, match="Invalid source intake answers"):
        intake_inputs.review(
            answers=choices.model_copy(update={"answers": "private-invalid"}),
            answers_confirmed=True,
        )
    monkeypatch.setattr("resumeforge.resume.intake.INTAKE_VERSION", "future-policy")
    with pytest.raises(ResumeError, match="different intake policy"):
        intake_inputs.review(answers=choices, answers_confirmed=True)
    monkeypatch.setattr("resumeforge.resume.intake.INTAKE_VERSION", choices.intake_version)
    monkeypatch.setattr("resumeforge.resume.intake.MAX_INPUT_BYTES", 1)
    with pytest.raises(ResumeError, match="input byte limit"):
        intake_inputs.review(answers=choices, answers_confirmed=True)
    with pytest.raises(ResumeError, match="output byte limit"):
        intake_inputs.review()
    monkeypatch.setattr(
        "resumeforge.resume.intake.MAX_INPUT_BYTES", len(choices.model_dump_json().encode())
    )
    with pytest.raises(ResumeError, match="output byte limit"):
        intake_inputs.review(answers=choices, answers_confirmed=True)


def test_question_policy_changes_fail_and_output_failures_are_sanitized(
    intake_inputs: IntakeInputs,
) -> None:
    original = intake_inputs.review().review
    section = original.document.sections[0]
    changed = section.items[0].model_copy(update={"review_questions": ("Changed question",)})
    document = original.document.model_copy(
        update={"sections": (section.model_copy(update={"items": (changed,)}),)}
    )
    review = original.model_copy(update={"document": document})
    with (
        patch("resumeforge.resume.intake.review_section_content", return_value=review),
        pytest.raises(ResumeError, match="question policy changed"),
    ):
        intake_inputs.review()
    with (
        patch(
            "resumeforge.resume.intake.SourceIntakeTemplate",
            side_effect=ValueError("private-value"),
        ),
        pytest.raises(ResumeError, match="Invalid source intake output") as error,
    ):
        intake_inputs.review()
    assert "private-value" not in str(error.value)


def test_no_default_review_or_implicit_draft(intake_inputs: IntakeInputs) -> None:
    inputs = intake_inputs
    with pytest.raises(ResumeError, match="Explicitly confirm"):
        review_source_intake(
            inputs.profile,
            inputs.job,
            inputs.requirements,
            inputs.selection,
            inputs.draft,
            inputs.content,
        )
    inputs.draft = None  # type: ignore[assignment]
    with pytest.raises(ResumeError, match="explicit wording draft"):
        inputs.review()


@pytest.mark.parametrize(
    "text",
    [
        "private-invalid",
        '{"answers":[],"answers":[]}',
        '{"schema_version":NaN}',
        "[" * 40 + "0" + "]" * 40,
        "\ud800",
        "x" * 1_048_577,
    ],
)
def test_malformed_answers_remain_bounded_and_safe(text: str) -> None:
    with pytest.raises(ResumeError) as error:
        parse_source_intake_answers(text)
    assert "private-" not in str(error.value)


def test_loader_and_wrong_envelopes_are_rejected(
    intake_inputs: IntakeInputs, tmp_path: Path
) -> None:
    path = tmp_path / "answers.json"
    with pytest.raises(InputError):
        load_source_intake_answers(path)
    choices = intake_inputs.answers()
    path.write_text("\ufeff" + choices.model_dump_json())
    assert load_source_intake_answers(path) == choices
    with pytest.raises(ResumeError):
        parse_source_intake_answers(intake_inputs.review().model_dump_json())


@pytest.mark.parametrize("mode", ["omitted_text", "null_disposition", "escaped_surrogate"])
def test_explicit_fields_and_valid_unicode_are_required(
    intake_inputs: IntakeInputs, mode: str
) -> None:
    data = intake_inputs.answers().model_dump(mode="json")
    answer = data["answers"][0]
    if mode == "omitted_text":
        del answer["text"]
    elif mode == "null_disposition":
        answer["disposition"] = None
    else:
        answer["text"] = "\ud800"
    with pytest.raises(ResumeError):
        parse_source_intake_answers(json.dumps(data))


def test_pending_output_schemas_cannot_prefill_choices_or_promote_answers(
    intake_inputs: IntakeInputs,
) -> None:
    report = intake_inputs.review()
    pending = report.answer_template.answers[0]
    for field, value in (("disposition", "answered"), ("text", "Guessed text")):
        with pytest.raises(ValidationError):
            type(pending).model_validate({**pending.model_dump(), field: value})
    response = report.responses[0]
    for field, state in (("verified", True), ("review_status", "approved_by_user")):
        with pytest.raises(ValidationError):
            type(response).model_validate({**response.model_dump(), field: state})
    with pytest.raises(ValidationError):
        SourceIntakeReview.model_validate({**report.model_dump(), "profile_write_authorized": True})
