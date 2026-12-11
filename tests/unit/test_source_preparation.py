"""Explicit exact-answer/parent preparation never mutates or promotes profile evidence."""

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from pydantic import ValidationError
from test_intake_source_decisions import Inputs
from test_intake_source_decisions import inputs as inputs

from resumeforge.inputs import InputError
from resumeforge.matching import match_evidence
from resumeforge.planning import PlanSelection
from resumeforge.profile import UserProfile
from resumeforge.resume import (
    ResumeError,
    SourcePreparationMappings,
    SourcePreparationResult,
    load_source_preparation_mappings,
    parse_intake_source_decisions,
    parse_resume_document,
    parse_source_intake_answers,
    parse_source_preparation_mappings,
    prepare_sources,
    review_resume,
    review_source_intake,
)


def mappings_for(inputs: Inputs, *, count: int = 2) -> SourcePreparationMappings:
    reviewed = inputs.apply()
    data = reviewed.review.answer_template.model_dump(mode="json", exclude={"answers"})
    data.update(
        preparation_version="source-preparation-v1",
        source_decision_version=reviewed.decision_version,
        answers_model_sha256=reviewed.review.answers_model_sha256,
        source_decisions_model_sha256=reviewed.decisions_model_sha256,
        mappings=[
            {
                "source_ref": r.source_ref,
                "question_index": r.question_index,
                "answer_sha256": r.answer_sha256,
                "entry_id": "edu_example",
                "accomplishment_id": f"acc_new_{index}",
                "reason": "Explicit fictional parent choice, not inferred from citations.",
            }
            for index, r in enumerate(reviewed.review.responses[:count])
        ],
    )
    return parse_source_preparation_mappings(json.dumps(data))


def prepare(
    inputs: Inputs, mappings: SourcePreparationMappings | None = None, **flags: Any
) -> SourcePreparationResult:
    choices = inputs.decisions()
    return prepare_sources(
        inputs.profile,
        inputs.job,
        inputs.requirements,
        inputs.selection,
        inputs.draft,
        inputs.content,
        inputs.answers,
        choices,
        mappings if mappings is not None else mappings_for(inputs),
        **{
            "requirements_reviewed": True,
            "selection_reviewed": True,
            "content_selection_reviewed": True,
            "answers_confirmed": True,
            "source_decisions_confirmed": True,
            "mappings_confirmed": True,
            **flags,
        },
    )


def test_exact_pending_proposals_never_promote_or_change_sources(inputs: Inputs) -> None:
    before = (
        inputs.profile.model_dump_json(),
        inputs.draft.model_dump_json(),
        inputs.answers.model_dump_json(),
    )
    matching = match_evidence(
        inputs.profile, inputs.job, inputs.requirements, requirements_reviewed=True
    )
    with patch("socket.socket", side_effect=AssertionError("Offline")):
        result = prepare(inputs)
    assert result.status == "pending_promotion_review" and result.scope == "source_preparation_only"
    assert not any(
        (
            result.profile_write_authorized,
            result.promotion_authorized,
            result.claim_use_authorized,
            result.rendering_authorized,
        )
    )
    assert len(result.document.items) == 2 and len(result.review.responses) == 4
    for index, item in enumerate(result.document.items):
        proposal = item.proposal
        assert proposal is not None and item.issue is None
        assert proposal.statement == inputs.answers.answers[index].text
        assert proposal.entry_id == "edu_example" and item.section == "education"
        assert proposal.id == f"acc_new_{index}" and not proposal.verified
        assert (
            proposal.completion_status == "unknown"
            and not proposal.metrics
            and not proposal.technologies
        )
        assert proposal.review_status == "pending_promotion_review"
        assert item.entry_completion_status == inputs.profile.education[0].completion_status
    assert result.review == inputs.apply() and result == prepare(inputs)
    assert (
        "alex@example.com" not in result.model_dump_json()
        and "Alex Example" not in result.model_dump_json()
    )
    assert before == (
        inputs.profile.model_dump_json(),
        inputs.draft.model_dump_json(),
        inputs.answers.model_dump_json(),
    )
    assert matching == match_evidence(
        inputs.profile, inputs.job, inputs.requirements, requirements_reviewed=True
    )
    with pytest.raises(ValidationError):
        result.promotion_authorized = False
    with pytest.raises(ValidationError):
        SourcePreparationResult.model_validate(
            {**result.model_dump(), "claim_use_authorized": True}
        )
    proposal = result.document.items[0].proposal
    assert proposal is not None
    for field, value in (
        ("verified", True),
        ("completion_status", "completed"),
        ("metrics", ("99%",)),
        ("technologies", ("Python",)),
    ):
        with pytest.raises(ValidationError):
            type(proposal).model_validate({**proposal.model_dump(), field: value})


@pytest.mark.parametrize(
    "mode", ["reject", "needs_revision", "missing", "uncertain", "declined", "not_applicable"]
)
def test_unaccepted_mappings_stay_visible_without_proposals(inputs: Inputs, mode: str) -> None:
    if mode in ("uncertain", "declined", "not_applicable"):
        data = inputs.answers.model_dump(mode="json")
        data["answers"][0].update(disposition=mode, text=None)
        inputs.answers = parse_source_intake_answers(json.dumps(data))
    choices = inputs.decisions().model_dump(mode="json")
    if mode in ("reject", "needs_revision"):
        choices["responses"][0]["decision"] = mode
    elif mode == "missing":
        choices["responses"] = choices["responses"][1:]
    decisions = parse_intake_source_decisions(json.dumps(choices))
    with patch.object(inputs, "decisions", return_value=decisions):
        mapped = mappings_for(inputs)
        result = prepare(inputs, mapped)
    assert result.status == "needs_source_review"
    assert result.document.items[0].issue == "source_not_accepted"
    assert result.document.items[0].proposal is None
    assert result.document.items[0].mapping == mapped.mappings[0]
    assert result.document.items[1].proposal is not None
    assert result.review.review.responses[0].text == inputs.answers.answers[0].text


def test_unmapped_rejections_do_not_authorize_or_block_selected_accepted_subset(
    inputs: Inputs,
) -> None:
    data = inputs.decisions().model_dump(mode="json")
    data["responses"][-1]["decision"] = "reject"
    with patch.object(
        inputs, "decisions", return_value=parse_intake_source_decisions(json.dumps(data))
    ):
        result = prepare(inputs)
    assert result.status == "pending_promotion_review" and result.review.status == "has_rejections"
    assert len(result.document.items) == 2 and len(result.review.responses) == 4
    assert not result.promotion_authorized


def test_empty_mapping_cannot_pass(inputs: Inputs) -> None:
    result = prepare(inputs, mappings_for(inputs, count=0))
    assert result.status == "needs_mapping" and not result.document.items


def test_conflicts_keep_all_mappings_without_preparing_unaccepted_text(inputs: Inputs) -> None:
    inputs.selection.max_total_bullets = 1
    inputs.draft = review_resume(
        inputs.profile,
        inputs.job,
        inputs.requirements,
        inputs.selection,
        requirements_reviewed=True,
        selection_reviewed=True,
    ).document
    # Rebind only the fictional answer fixture deliberately; production has no migration.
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
    rebound = pending.answer_template.model_dump(mode="json")
    rebound["answers"] = [a.model_dump(mode="json") for a in inputs.answers.answers]
    inputs.answers = parse_source_intake_answers(json.dumps(rebound))
    result = prepare(inputs)
    assert result.status == "blocked_by_plan" and len(result.document.items) == 2
    assert all(i.issue == "plan_conflict" and i.proposal is None for i in result.document.items)


@pytest.mark.parametrize(
    "field",
    [
        "plan_sha256",
        "wording_document_sha256",
        "content_selection_sha256",
        "content_document_sha256",
        "answers_model_sha256",
        "source_decisions_model_sha256",
    ],
)
def test_all_snapshot_bindings_checked(inputs: Inputs, field: str) -> None:
    with pytest.raises(ResumeError, match="different source, answer or decision snapshots"):
        prepare(inputs, mappings_for(inputs).model_copy(update={field: "0" * 64}))


@pytest.mark.parametrize(
    "mode",
    [
        "unknown_ref",
        "wrong_answer",
        "missing_answer",
        "unknown_parent",
        "unselected_parent",
        "excluded_parent",
        "required_only_parent",
        "existing_id",
    ],
)
def test_valid_hashes_cannot_bypass_reference_parent_or_id_gates(inputs: Inputs, mode: str) -> None:
    if mode == "required_only_parent":
        inputs.selection.entries = inputs.selection.entries[1:]
        inputs.draft = review_resume(
            inputs.profile,
            inputs.job,
            inputs.requirements,
            inputs.selection,
            requirements_reviewed=True,
            selection_reviewed=True,
        ).document
    elif mode == "excluded_parent":
        inputs.profile.resume_preferences.excluded_entry_ids = ["org_computing"]
    if mode in ("required_only_parent", "excluded_parent"):
        pending = review_source_intake(
            inputs.profile,
            inputs.job,
            inputs.requirements,
            inputs.selection,
            inputs.draft
            if mode == "required_only_parent"
            else review_resume(
                inputs.profile,
                inputs.job,
                inputs.requirements,
                inputs.selection,
                requirements_reviewed=True,
                selection_reviewed=True,
            ).document,
            inputs.content,
            requirements_reviewed=True,
            selection_reviewed=True,
            content_selection_reviewed=True,
        )
        inputs.draft = pending.review.wording_review.document
        data = pending.answer_template.model_dump(mode="json")
        data["answers"] = [a.model_dump(mode="json") for a in inputs.answers.answers]
        inputs.answers = parse_source_intake_answers(json.dumps(data))
    data = mappings_for(inputs).model_dump(mode="json")
    item = data["mappings"][0]
    if mode == "unknown_ref":
        item["source_ref"] = "private_unknown"
    elif mode == "wrong_answer":
        item["answer_sha256"] = data["mappings"][1]["answer_sha256"]
    elif mode == "missing_answer":
        answers = inputs.answers.model_dump(mode="json")
        answers["answers"] = answers["answers"][1:]
        inputs.answers = parse_source_intake_answers(json.dumps(answers))
        review = inputs.apply()
        data["answers_model_sha256"] = review.review.answers_model_sha256
        data["source_decisions_model_sha256"] = review.decisions_model_sha256
    elif mode in ("unselected_parent", "excluded_parent"):
        item["entry_id"] = "org_computing"
    elif mode == "unknown_parent":
        item["entry_id"] = "exp_private_unknown"
    elif mode == "existing_id":
        item["accomplishment_id"] = "acc_api"
    with pytest.raises(ResumeError) as error:
        prepare(inputs, parse_source_preparation_mappings(json.dumps(data)))
    assert "private_unknown" not in str(error.value)


def test_mapping_order_is_explicit_not_source_or_relevance_order(inputs: Inputs) -> None:
    mappings = mappings_for(inputs)
    first = prepare(inputs, mappings)
    second = prepare(
        inputs, mappings.model_copy(update={"mappings": tuple(reversed(mappings.mappings))})
    )
    assert first.document.items == tuple(reversed(second.document.items))
    assert first.document_sha256 != second.document_sha256


@pytest.mark.parametrize("section", list(UserProfile.SECTION_PREFIXES))
def test_explicit_parents_across_all_background_sections(inputs: Inputs, section: str) -> None:
    parent = getattr(inputs.profile, section)[0]
    inputs.profile.resume_preferences.excluded_entry_ids = [
        ref for ref in inputs.profile.resume_preferences.excluded_entry_ids if ref != parent.id
    ]
    selection = inputs.selection.model_dump(mode="json")
    if parent.id not in {e.entry_id for e in inputs.selection.entries}:
        selection["entries"].append({"entry_id": parent.id, "accomplishment_ids": []})
    inputs.selection = PlanSelection.model_validate_json(json.dumps(selection))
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
    mapped = mappings_for(inputs).model_dump(mode="json")
    mapped["mappings"][0]["entry_id"] = parent.id
    result = prepare(inputs, parse_source_preparation_mappings(json.dumps(mapped)))
    item = result.document.items[0]
    assert item.section == section and item.entry_completion_status == parent.completion_status
    assert item.proposal is not None and item.proposal.completion_status == "unknown"


def test_changed_source_decision_reason_invalidates_old_mapping(inputs: Inputs) -> None:
    mapped = mappings_for(inputs)
    data = inputs.decisions().model_dump(mode="json")
    data["responses"][0]["reason"] += " Newly reviewed scope."
    with (
        patch.object(
            inputs, "decisions", return_value=parse_intake_source_decisions(json.dumps(data))
        ),
        pytest.raises(ResumeError, match="different source, answer or decision snapshots"),
    ):
        prepare(inputs, mapped)


def test_inconsistent_accepted_empty_answer_fails_closed(inputs: Inputs) -> None:
    mapped = mappings_for(inputs)
    reviewed = inputs.apply()
    response = reviewed.review.responses[0].model_copy(update={"text": None})
    altered = reviewed.model_copy(
        update={
            "review": reviewed.review.model_copy(
                update={"responses": (response, *reviewed.review.responses[1:])}
            )
        }
    )
    with (
        patch("resumeforge.resume.preparation.apply_intake_source_decisions", return_value=altered),
        pytest.raises(ResumeError, match="exact nonempty answered"),
    ):
        prepare(inputs, mapped)


@pytest.mark.parametrize(
    "mode",
    [
        "duplicate_source",
        "duplicate_id",
        "replacement_text",
        "self_verified",
        "completion",
        "blank_reason",
        "bad_index",
        "bool_index",
        "bad_parent",
        "too_many",
    ],
)
def test_strict_mapping_schema_has_no_inference_or_approval_fields(
    inputs: Inputs, mode: str
) -> None:
    data = mappings_for(inputs).model_dump(mode="json")
    item = data["mappings"][0]
    if mode == "duplicate_source":
        data["mappings"].append({**item, "accomplishment_id": "acc_other"})
    elif mode == "duplicate_id":
        data["mappings"][1]["accomplishment_id"] = item["accomplishment_id"]
    elif mode == "replacement_text":
        item["statement"] = "private-invented-fact"
    elif mode == "self_verified":
        item["verified"] = True
    elif mode == "completion":
        item["completion_status"] = "completed"
    elif mode == "blank_reason":
        item["reason"] = " \t"
    elif mode == "bad_index":
        item["question_index"] = 2
    elif mode == "bool_index":
        item["question_index"] = True
    elif mode == "bad_parent":
        item["entry_id"] = "skills.python.0"
    else:
        data["mappings"] = [
            {**item, "source_ref": f"skills.other.{i}", "accomplishment_id": f"acc_new_{i}"}
            for i in range(1025)
        ]
    with pytest.raises(ResumeError) as error:
        parse_source_preparation_mappings(json.dumps(data))
    assert "private-" not in str(error.value)


@pytest.mark.parametrize(
    "flag",
    [
        "requirements_reviewed",
        "selection_reviewed",
        "content_selection_reviewed",
        "answers_confirmed",
        "source_decisions_confirmed",
        "mappings_confirmed",
    ],
)
@pytest.mark.parametrize("value", [False, 1, None, "true"])
def test_exact_six_flags_precede_inspection(inputs: Inputs, flag: str, value: Any) -> None:
    mapped = mappings_for(inputs)
    with (
        patch(
            "resumeforge.resume.preparation.apply_intake_source_decisions",
            side_effect=AssertionError("No inspection"),
        ),
        pytest.raises(ResumeError, match="Explicitly confirm"),
    ):
        prepare(inputs, mapped, **{flag: value})


def test_revalidation_bounds_policy_and_safe_failures(
    inputs: Inputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    mapped = mappings_for(inputs)
    with pytest.raises(ResumeError, match="Invalid source preparation inputs"):
        prepare(inputs, mapped.model_copy(update={"mappings": "private-invalid"}))
    monkeypatch.setattr("resumeforge.resume.preparation.PREPARATION_VERSION", "future-policy")
    with pytest.raises(ResumeError, match="different preparation policy"):
        prepare(inputs, mapped)
    monkeypatch.setattr(
        "resumeforge.resume.preparation.PREPARATION_VERSION", mapped.preparation_version
    )
    monkeypatch.setattr("resumeforge.resume.preparation.MAX_INPUT_BYTES", 1)
    with pytest.raises(ResumeError, match="input byte limit"):
        prepare(inputs, mapped)
    monkeypatch.setattr(
        "resumeforge.resume.preparation.MAX_INPUT_BYTES", len(mapped.model_dump_json().encode())
    )
    with pytest.raises(ResumeError, match="output byte limit"):
        prepare(inputs, mapped)
    monkeypatch.setattr("resumeforge.resume.preparation.MAX_INPUT_BYTES", 1_048_576)
    with (
        patch(
            "resumeforge.resume.preparation.PendingSourceAccomplishment",
            side_effect=ValueError("private-error"),
        ),
        pytest.raises(ResumeError, match="Invalid source preparation output") as error,
    ):
        prepare(inputs, mapped)
    assert "private-error" not in str(error.value)


def test_loaders_and_output_envelopes_are_not_mapping_or_draft_inputs(
    inputs: Inputs, tmp_path: Path
) -> None:
    path = tmp_path / "mappings.json"
    with pytest.raises(InputError):
        load_source_preparation_mappings(path)
    mapped = mappings_for(inputs)
    path.write_text("\ufeff" + mapped.model_dump_json())
    assert load_source_preparation_mappings(path) == mapped
    result = prepare(inputs, mapped)
    for text in (
        result.model_dump_json(),
        result.document.model_dump_json(),
        '{"x":1,"x":2}',
        '{"x":NaN}',
        "[" * 40 + "0" + "]" * 40,
        "\ud800",
        "x" * 1_048_577,
    ):
        with pytest.raises(ResumeError):
            parse_source_preparation_mappings(text)
    with pytest.raises(ResumeError):
        parse_resume_document(result.model_dump_json())
