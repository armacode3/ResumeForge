"""Installed source review preserves pending answers and all independent resume gates."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from resumeforge.cli import app

pytestmark = pytest.mark.integration
runner = CliRunner()


def choices_for(report: dict[str, Any]) -> dict[str, Any]:
    bindings = {k: v for k, v in report["answer_template"].items() if k != "answers"}
    return {
        **bindings,
        "decision_version": "intake-source-decisions-v1",
        "answers_model_sha256": report["answers_model_sha256"],
        "responses": [
            {
                "source_ref": r["source_ref"],
                "question_index": r["question_index"],
                "answer_sha256": r["answer_sha256"],
                "decision": "accept_as_source",
                "reason": "Synthetic whole-statement user attestation, not source truth.",
                "acknowledged_findings": [
                    f
                    for f in report["findings"]
                    if f["source_ref"] == r["source_ref"]
                    and f["question_index"] == r["question_index"]
                ],
            }
            for r in report["responses"]
            if r["response_received"]
        ],
    }


@pytest.fixture
def decision_args(
    sample_source: str, sample_path: Path, job_path: Path, mock_response_path: Path, tmp_path: Path
) -> list[str]:
    profile = tmp_path / "profile.md"
    profile.write_text(
        sample_source.replace("min_bullets_per_entry: 1", "min_bullets_per_entry: 0")
    )
    args = [
        "review-resume",
        "--profile",
        str(profile),
        "--job",
        str(job_path),
        "--requirements",
        str(mock_response_path),
        "--selection",
        str(sample_path.parents[1] / "content/backend_intern.plan.json"),
        "--confirm-review",
    ]
    seed = runner.invoke(app, args)
    assert seed.exit_code == 0, seed.output
    draft = tmp_path / "draft.json"
    draft.write_text(json.dumps(json.loads(seed.stdout)["document"]))
    args[0] = "review-intake"
    args += [
        "--draft",
        str(draft),
        "--content-selection",
        str(sample_path.parents[1] / "content/backend_intern.content.json"),
    ]
    blank = runner.invoke(app, args)
    assert blank.exit_code == 0, blank.output
    answers = json.loads(blank.stdout)["answer_template"]
    for answer in answers["answers"]:
        answer.update(
            disposition="answered",
            text="  Évaluated in class under supervision.\nNot production.  ",
        )
    path = tmp_path / "answers.json"
    path.write_text(json.dumps(answers))
    args += ["--answers", str(path), "--confirm-answers"]
    pending = runner.invoke(app, args)
    assert pending.exit_code == 0, pending.output
    choices = tmp_path / "source-decisions.json"
    choices.write_text(json.dumps(choices_for(json.loads(pending.stdout))))
    return [*args, "--decisions", str(choices), "--confirm-decisions"]


def test_installed_source_decisions_are_read_only_and_separate(
    decision_args: list[str], tmp_path: Path
) -> None:
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    process = subprocess.run(
        [sys.executable, "-m", "resumeforge", *decision_args],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert process.returncode == 0, process.stderr
    result = json.loads(process.stdout)
    assert result["status"] == "source_statements_reviewed_by_user"
    assert result["scope"] == "intake_source_statements_only"
    assert not result["claim_use_authorized"] and not result["profile_write_authorized"]
    assert not result["rendering_authorized"]
    assert all(r["review_status"] == "accepted_as_source_by_user" for r in result["responses"])
    assert all(
        not r["verified"] and r["review_status"] == "pending_source_review"
        for r in result["review"]["responses"]
    )
    assert "alex@example.com" not in process.stdout and "Alex Example" not in process.stdout
    assert before == {p: p.read_bytes() for p in tmp_path.iterdir()}


@pytest.mark.parametrize(
    "remove",
    ["--confirm-review", "--confirm-answers", "--confirm-decisions", "--answers", "--decisions"],
)
def test_confirmation_pairs_precede_reads(decision_args: list[str], remove: str) -> None:
    args = decision_args.copy()
    index = args.index(remove)
    del args[index : index + (1 if remove.startswith("--confirm") else 2)]
    with patch("resumeforge.cli.load_job", side_effect=AssertionError("No source reads")):
        result = runner.invoke(app, args)
    assert result.exit_code == 2 and result.stdout == ""


def test_decisions_without_answer_input_are_usage_error(decision_args: list[str]) -> None:
    args = decision_args.copy()
    index = args.index("--answers")
    del args[index : index + 2]
    args.remove("--confirm-answers")
    with patch("resumeforge.cli.load_job", side_effect=AssertionError("No reads")):
        result = runner.invoke(app, args)
    assert result.exit_code == 2 and result.stdout == ""


@pytest.mark.parametrize("mode", ["empty", "partial", "reject", "needs_revision", "uncertain"])
def test_pending_and_rejected_choices_exit_three(decision_args: list[str], mode: str) -> None:
    path = Path(decision_args[decision_args.index("--decisions") + 1])
    data = json.loads(path.read_text())
    if mode == "uncertain":
        answers_path = Path(decision_args[decision_args.index("--answers") + 1])
        answers = json.loads(answers_path.read_text())
        answers["answers"][0].update(disposition="uncertain", text=None)
        answers_path.write_text(json.dumps(answers))
        report = runner.invoke(app, decision_args[: decision_args.index("--decisions")])
        assert report.exit_code == 0
        data = choices_for(json.loads(report.stdout))
    elif mode in ("empty", "partial"):
        data["responses"] = data["responses"][: (0 if mode == "empty" else 1)]
    else:
        data["responses"][0]["decision"] = mode
    path.write_text(json.dumps(data))
    result = runner.invoke(app, decision_args)
    assert result.exit_code == 3, result.output
    report = json.loads(result.stdout)
    assert report["status"] == ("has_rejections" if mode == "reject" else "needs_review")
    assert not report["claim_use_authorized"] and len(report["review"]["responses"]) == 6


@pytest.mark.parametrize(
    "mode", ["malformed", "stale", "unknown", "answer_changed", "receipt", "missing_file", "limit"]
)
def test_invalid_source_decisions_emit_no_partial_or_private_output(
    decision_args: list[str], mode: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = Path(decision_args[decision_args.index("--decisions") + 1])
    data = json.loads(path.read_text())
    if mode == "malformed":
        path.write_text('{"private-extra":"private-value"}')
    elif mode == "stale":
        data["answers_model_sha256"] = "0" * 64
        path.write_text(json.dumps(data))
    elif mode == "unknown":
        data["responses"][0]["source_ref"] = "private_unknown"
        path.write_text(json.dumps(data))
    elif mode == "answer_changed":
        answers_path = Path(decision_args[decision_args.index("--answers") + 1])
        answers = json.loads(answers_path.read_text())
        answers["answers"][0]["text"] += "private-sentinel"
        answers_path.write_text(json.dumps(answers))
    elif mode == "receipt":
        report = runner.invoke(app, decision_args)
        assert report.exit_code == 0
        path.write_text(report.stdout)
    elif mode == "missing_file":
        path.unlink()
    else:
        monkeypatch.setattr("resumeforge.resume.intake_decisions.MAX_INPUT_BYTES", 4096)
    result = runner.invoke(app, decision_args)
    assert result.exit_code == 1 and result.stdout == ""
    assert "private-" not in result.output and "private_unknown" not in result.output
    assert "Traceback" not in result.output


def test_malformed_decisions_precede_profile_access(decision_args: list[str]) -> None:
    path = Path(decision_args[decision_args.index("--decisions") + 1])
    path.write_text('{"private":"invalid"}')
    with patch("resumeforge.cli.load_profile", side_effect=AssertionError("No profile read")):
        result = runner.invoke(app, decision_args)
    assert result.exit_code == 1 and result.stdout == ""


def test_current_plan_conflicts_block_source_acceptance(decision_args: list[str]) -> None:
    profile = Path(decision_args[decision_args.index("--profile") + 1])
    profile.write_text(
        profile.read_text().replace("min_bullets_per_entry: 0", "min_bullets_per_entry: 1")
    )
    base = decision_args[: decision_args.index("--draft")]
    base[0] = "review-resume"
    seed = runner.invoke(app, base)
    assert seed.exit_code == 3
    Path(decision_args[decision_args.index("--draft") + 1]).write_text(
        json.dumps(json.loads(seed.stdout)["document"])
    )
    blank_args = decision_args[: decision_args.index("--answers")]
    blank = runner.invoke(app, blank_args)
    assert blank.exit_code == 3
    answers_path = Path(decision_args[decision_args.index("--answers") + 1])
    answers = json.loads(blank.stdout)["answer_template"]
    answers["answers"] = json.loads(answers_path.read_text())["answers"]
    answers_path.write_text(json.dumps(answers))
    inspected = runner.invoke(app, decision_args[: decision_args.index("--decisions")])
    assert inspected.exit_code == 3
    Path(decision_args[decision_args.index("--decisions") + 1]).write_text(
        json.dumps(choices_for(json.loads(inspected.stdout)))
    )
    result = runner.invoke(app, decision_args)
    assert result.exit_code == 3
    report = json.loads(result.stdout)
    assert report["status"] == "blocked_by_plan"
    assert all(r["review_status"] == "blocked_by_plan" for r in report["responses"])


def test_acceptance_never_clears_assembly_or_enters_other_scopes(
    decision_args: list[str], sample_path: Path
) -> None:
    source_args = decision_args[: decision_args.index("--answers")]
    assembly_args = source_args.copy()
    assembly_args[0] = "assemble-resume"
    assembly_args += [
        "--metadata-selection",
        str(sample_path.parents[1] / "metadata/backend_intern.fields.json"),
    ]
    before = runner.invoke(app, assembly_args)
    assert before.exit_code == 3
    with (
        patch("socket.socket", side_effect=AssertionError("Offline")),
        patch("resumeforge.cli.OllamaProvider", side_effect=AssertionError("No provider")),
    ):
        accepted = runner.invoke(app, decision_args)
    assert accepted.exit_code == 0
    after = runner.invoke(app, assembly_args)
    assert after.exit_code == 3 and after.stdout == before.stdout
    choices = Path(decision_args[decision_args.index("--decisions") + 1])
    source_args[0] = "review-content"
    rejected = runner.invoke(
        app, [*source_args, "--decisions", str(choices), "--confirm-decisions"]
    )
    assert rejected.exit_code == 1 and rejected.stdout == ""
