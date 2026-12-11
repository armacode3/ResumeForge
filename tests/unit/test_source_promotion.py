"""Exact-addition permission is not verified evidence, a profile mutation or resume approval."""

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from pydantic import ValidationError
from test_intake_source_decisions import Inputs
from test_intake_source_decisions import inputs as inputs
from test_source_preparation import mappings_for, prepare

from resumeforge.inputs import InputError
from resumeforge.resume import (
    ResumeError,
    SourcePreparationMappings,
    SourcePromotionDecisions,
    SourcePromotionResult,
    apply_source_promotion_decisions,
    load_source_promotion_decisions,
    parse_intake_source_decisions,
    parse_resume_document,
    parse_source_intake_answers,
    parse_source_preparation_mappings,
    parse_source_promotion_decisions,
    review_resume,
    review_source_intake,
)


def decisions_for(inputs: Inputs, mapped: SourcePreparationMappings) -> SourcePromotionDecisions:
    prepared = prepare(inputs, mapped)
    doc = prepared.document
    return parse_source_promotion_decisions(
        json.dumps(
            {
                "schema_version": 1,
                "promotion_version": "source-promotion-decisions-v1",
                "preparation_version": doc.preparation_version,
                "plan_sha256": doc.plan_sha256,
                "preparation_document_sha256": prepared.document_sha256,
                "mappings_model_sha256": doc.mappings_model_sha256,
                "source_decisions_model_sha256": doc.source_decisions_model_sha256,
                "additions": [
                    {
                        "accomplishment_id": i.mapping.accomplishment_id,
                        "decision": "approve_addition",
                        "reason": "Synthetic exact-addition permission only.",
                        "statement_confirmed": True,
                        "parent_relationship_confirmed": True,
                    }
                    for i in doc.items
                ],
            }
        )
    )


def apply(
    inputs: Inputs,
    mapped: SourcePreparationMappings | None = None,
    choices: SourcePromotionDecisions | None = None,
    **flags: Any,
) -> SourcePromotionResult:
    mappings = mapped if mapped is not None else mappings_for(inputs)
    decisions = choices if choices is not None else decisions_for(inputs, mappings)
    return apply_source_promotion_decisions(
        inputs.profile,
        inputs.job,
        inputs.requirements,
        inputs.selection,
        inputs.draft,
        inputs.content,
        inputs.answers,
        inputs.decisions(),
        mappings,
        decisions,
        **{
            "requirements_reviewed": True,
            "selection_reviewed": True,
            "content_selection_reviewed": True,
            "answers_confirmed": True,
            "source_decisions_confirmed": True,
            "mappings_confirmed": True,
            "promotion_decisions_confirmed": True,
            **flags,
        },
    )


def test_whole_exact_addition_permission_never_mutates_or_verifies_profile(inputs: Inputs) -> None:
    before = (
        inputs.profile.model_dump_json(),
        inputs.draft.model_dump_json(),
        inputs.answers.model_dump_json(),
    )
    prepared = prepare(inputs)
    with patch("socket.socket", side_effect=AssertionError("Offline")):
        result = apply(inputs)
    assert result.status == "profile_additions_approved_by_user" and result.promotion_authorized
    assert result.scope == "prepared_profile_additions_only"
    assert (
        not result.profile_write_authorized
        and not result.claim_use_authorized
        and not result.rendering_authorized
    )
    assert all(
        a.addition_authorized and a.review_status == "approved_for_profile_addition"
        for a in result.additions
    )
    assert result.review == prepared and not result.review.promotion_authorized
    assert all(
        i.proposal is not None
        and not i.proposal.verified
        and i.proposal.completion_status == "unknown"
        and not i.proposal.metrics
        and not i.proposal.technologies
        for i in result.review.document.items
    )
    assert before == (
        inputs.profile.model_dump_json(),
        inputs.draft.model_dump_json(),
        inputs.answers.model_dump_json(),
    )
    assert result == apply(inputs) and "alex@example.com" not in result.model_dump_json()
    with pytest.raises(ValidationError):
        result.promotion_authorized = False
    with pytest.raises(ValidationError):
        SourcePromotionResult.model_validate(
            {**result.model_dump(), "profile_write_authorized": True}
        )


@pytest.mark.parametrize("field", ["statement_confirmed", "parent_relationship_confirmed"])
def test_independent_item_confirmations_are_required(inputs: Inputs, field: str) -> None:
    mapped = mappings_for(inputs)
    data = decisions_for(inputs, mapped).model_dump(mode="json")
    data["additions"][0][field] = False
    result = apply(inputs, mapped, parse_source_promotion_decisions(json.dumps(data)))
    assert result.status == "needs_review" and not result.promotion_authorized
    assert not result.additions[0].addition_authorized and result.additions[1].addition_authorized
    assert result.additions[0].review_status == "pending_promotion_review"


@pytest.mark.parametrize("mode", ["partial", "none", "reject", "needs_revision", "empty_mapping"])
def test_partial_rejected_revision_and_empty_sets_never_pass(inputs: Inputs, mode: str) -> None:
    mapped = mappings_for(inputs, count=0 if mode == "empty_mapping" else 2)
    data = decisions_for(inputs, mapped).model_dump(mode="json")
    if mode in ("partial", "none"):
        data["additions"] = data["additions"][:1] if mode == "partial" else []
    elif mode != "empty_mapping":
        data["additions"][0].update(
            decision=mode, reason="  Preserve full qualifiers and parent scope.  "
        )
    result = apply(inputs, mapped, parse_source_promotion_decisions(json.dumps(data)))
    assert result.status == ("has_rejections" if mode == "reject" else "needs_review")
    assert not result.promotion_authorized
    assert result.review == prepare(inputs, mapped)
    if mode in ("reject", "needs_revision"):
        assert result.additions[0].reason == data["additions"][0]["reason"]


@pytest.mark.parametrize(
    "mode", ["reject", "needs_revision", "uncertain", "declined", "not_applicable"]
)
def test_promotion_cannot_waive_missing_source_acceptance(inputs: Inputs, mode: str) -> None:
    if mode not in ("reject", "needs_revision"):
        data = inputs.answers.model_dump(mode="json")
        data["answers"][0].update(disposition=mode, text=None)
        inputs.answers = parse_source_intake_answers(json.dumps(data))
    source = inputs.decisions().model_dump(mode="json")
    if mode in ("reject", "needs_revision"):
        source["responses"][0]["decision"] = mode
    with patch.object(
        inputs, "decisions", return_value=parse_intake_source_decisions(json.dumps(source))
    ):
        result = apply(inputs)
    assert result.status == "needs_review" and not result.promotion_authorized
    assert result.review.document.items[0].proposal is None
    assert result.additions[0].review_status == "pending_promotion_review"
    assert result.additions[1].addition_authorized


def test_plan_conflict_dominates_but_rejection_and_revision_remain_visible(inputs: Inputs) -> None:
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
    mapped = mappings_for(inputs, count=4)
    data = decisions_for(inputs, mapped).model_dump(mode="json")
    data["additions"][0]["decision"] = "reject"
    data["additions"][1]["decision"] = "needs_revision"
    result = apply(inputs, mapped, parse_source_promotion_decisions(json.dumps(data)))
    assert result.status == "blocked_by_plan" and not result.promotion_authorized
    assert [a.review_status for a in result.additions] == [
        "rejected_by_user",
        "needs_revision",
        "blocked_by_plan",
        "blocked_by_plan",
    ]
    assert not any(a.addition_authorized for a in result.additions)


@pytest.mark.parametrize(
    "field",
    [
        "plan_sha256",
        "preparation_document_sha256",
        "mappings_model_sha256",
        "source_decisions_model_sha256",
    ],
)
def test_every_current_preparation_binding_is_checked(inputs: Inputs, field: str) -> None:
    mapped = mappings_for(inputs)
    choices = decisions_for(inputs, mapped).model_copy(update={field: "0" * 64})
    with pytest.raises(ResumeError, match="different source preparation snapshots"):
        apply(inputs, mapped, choices)


@pytest.mark.parametrize("change", ["parent", "new_id", "reason", "order"])
def test_old_permission_never_transfers_to_changed_proposals(inputs: Inputs, change: str) -> None:
    mapped = mappings_for(inputs)
    choices = decisions_for(inputs, mapped)
    data = mapped.model_dump(mode="json")
    if change == "parent":
        data["mappings"][0]["entry_id"] = "proj_queue"
    elif change == "new_id":
        data["mappings"][0]["accomplishment_id"] = "acc_other_new"
    elif change == "reason":
        data["mappings"][0]["reason"] += " Different mapping rationale."
    else:
        data["mappings"].reverse()
    with pytest.raises(ResumeError, match="different source preparation snapshots"):
        apply(inputs, parse_source_preparation_mappings(json.dumps(data)), choices)


def test_decision_order_cannot_reorder_additions_and_unknown_ids_fail(inputs: Inputs) -> None:
    mapped = mappings_for(inputs)
    choices = decisions_for(inputs, mapped)
    original = apply(inputs, mapped, choices)
    reordered = apply(
        inputs, mapped, choices.model_copy(update={"additions": tuple(reversed(choices.additions))})
    )
    assert original.additions == reordered.additions
    assert original.decisions_model_sha256 != reordered.decisions_model_sha256
    data = choices.model_dump(mode="json")
    data["additions"][0]["accomplishment_id"] = "acc_private_unknown"
    with pytest.raises(ResumeError, match="explicitly mapped") as error:
        apply(inputs, mapped, parse_source_promotion_decisions(json.dumps(data)))
    assert "private_unknown" not in str(error.value)


@pytest.mark.parametrize(
    "flag",
    [
        "requirements_reviewed",
        "selection_reviewed",
        "content_selection_reviewed",
        "answers_confirmed",
        "source_decisions_confirmed",
        "mappings_confirmed",
        "promotion_decisions_confirmed",
    ],
)
@pytest.mark.parametrize("value", [False, 1, None, "true"])
def test_seven_exact_confirmation_gates_precede_preparation(
    inputs: Inputs, flag: str, value: Any
) -> None:
    mapped = mappings_for(inputs)
    choices = decisions_for(inputs, mapped)
    with (
        patch(
            "resumeforge.resume.promotion.prepare_sources",
            side_effect=AssertionError("No preparation"),
        ),
        pytest.raises(ResumeError, match="Explicitly confirm"),
    ):
        apply(inputs, mapped, choices, **{flag: value})


@pytest.mark.parametrize(
    "mode",
    [
        "duplicate",
        "replacement",
        "verified",
        "completed",
        "blank_reason",
        "long_reason",
        "integer_confirmation",
        "missing_confirmation",
        "bad_hash",
        "old_policy",
        "too_many",
    ],
)
def test_strict_schema_rejects_fabrication_and_self_verification(inputs: Inputs, mode: str) -> None:
    data = decisions_for(inputs, mappings_for(inputs)).model_dump(mode="json")
    item = data["additions"][0]
    if mode == "duplicate":
        data["additions"].append(item)
    elif mode == "replacement":
        item["statement"] = "private-new-fact"
    elif mode == "verified":
        item["verified"] = True
    elif mode == "completed":
        item["completion_status"] = "completed"
    elif mode == "blank_reason":
        item["reason"] = " \t"
    elif mode == "long_reason":
        item["reason"] = "x" * 8193
    elif mode == "integer_confirmation":
        item["parent_relationship_confirmed"] = 1
    elif mode == "missing_confirmation":
        del item["statement_confirmed"]
    elif mode == "bad_hash":
        data["preparation_document_sha256"] = "private-invalid"
    elif mode == "old_policy":
        data["promotion_version"] = "source-promotion-decisions-v0"
    else:
        data["additions"] = [{**item, "accomplishment_id": f"acc_{i}"} for i in range(1025)]
    with pytest.raises(ResumeError) as error:
        parse_source_promotion_decisions(json.dumps(data))
    assert "private-" not in str(error.value)


def test_api_revalidation_limits_and_policy_fail_safe(
    inputs: Inputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    mapped = mappings_for(inputs)
    choices = decisions_for(inputs, mapped)
    with pytest.raises(ResumeError, match="Invalid source promotion decisions"):
        apply(inputs, mapped, choices.model_copy(update={"additions": "private-invalid"}))
    monkeypatch.setattr("resumeforge.resume.promotion.PROMOTION_VERSION", "future-policy")
    with pytest.raises(ResumeError, match="different policy"):
        apply(inputs, mapped, choices)
    monkeypatch.setattr("resumeforge.resume.promotion.PROMOTION_VERSION", choices.promotion_version)
    monkeypatch.setattr("resumeforge.resume.promotion.MAX_INPUT_BYTES", 1)
    with pytest.raises(ResumeError, match="input byte limit"):
        apply(inputs, mapped, choices)
    monkeypatch.setattr(
        "resumeforge.resume.promotion.MAX_INPUT_BYTES", len(choices.model_dump_json().encode())
    )
    with pytest.raises(ResumeError, match="output byte limit"):
        apply(inputs, mapped, choices)


def test_safe_loaders_and_no_receipt_authority(inputs: Inputs, tmp_path: Path) -> None:
    path = tmp_path / "promotions.json"
    with pytest.raises(InputError):
        load_source_promotion_decisions(path)
    mapped = mappings_for(inputs)
    choices = decisions_for(inputs, mapped)
    path.write_text("\ufeff" + choices.model_dump_json())
    assert load_source_promotion_decisions(path) == choices
    result = apply(inputs, mapped, choices)
    for text in (
        result.model_dump_json(),
        result.review.model_dump_json(),
        '{"x":0,"x":1}',
        '{"x":NaN}',
        "[" * 40 + "0" + "]" * 40,
        "\ud800",
        "x" * 1_048_577,
    ):
        with pytest.raises(ResumeError):
            parse_source_promotion_decisions(text)
    for parser in (
        parse_resume_document,
        parse_source_intake_answers,
        parse_intake_source_decisions,
        parse_source_preparation_mappings,
    ):
        with pytest.raises(ResumeError):
            parser(choices.model_dump_json())
