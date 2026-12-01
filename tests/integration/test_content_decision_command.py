"""Installed content attestations are independent, explicit, private and never render authority."""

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


def decisions_for(review: dict[str, Any]) -> dict[str, Any]:
    doc = review["document"]
    return {
        "schema_version": 1,
        "decision_version": "section-content-decisions-v1",
        "section_content_version": doc["section_content_version"],
        "plan_sha256": doc["plan_sha256"],
        "wording_document_sha256": doc["wording_document_sha256"],
        "content_selection_sha256": doc["content_selection_sha256"],
        "content_document_sha256": review["document_sha256"],
        "items": [
            {
                "source_ref": i["source_ref"],
                "decision": "approve",
                "reason": "Synthetic gate assertion only.",
                "context_disposition": "cited_usage_reviewed"
                if s["section"] == "skills"
                else "recorded_course_name_only",
                "source_passages": [
                    {
                        "accomplishment_id": c["accomplishment_id"],
                        "source_span": {
                            "start": 0,
                            "end": len(c["source_statement"]),
                            "text": c["source_statement"],
                        },
                    }
                    for c in i["cited_context"]
                ],
                "acknowledged_findings": [
                    f for f in review["findings"] if f["source_ref"] == i["source_ref"]
                ],
            }
            for s in doc["sections"]
            for i in s["items"]
        ],
    }


@pytest.fixture
def content_decision_args(
    sample_source: str, sample_path: Path, job_path: Path, mock_response_path: Path, tmp_path: Path
) -> list[str]:
    profile = tmp_path / "profile.md"
    profile.write_text(
        sample_source.replace("min_bullets_per_entry: 1", "min_bullets_per_entry: 0")
    )
    common = [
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
    seed = runner.invoke(app, ["review-resume", *common])
    assert seed.exit_code == 0, seed.output
    draft = tmp_path / "draft.json"
    draft.write_text(json.dumps(json.loads(seed.stdout)["document"]))
    selection = tmp_path / "content.json"
    data = json.loads((sample_path.parents[1] / "content/backend_intern.content.json").read_text())
    data["skills"] = data["skills"][:1]
    selection.write_text(json.dumps(data))
    args = ["review-content", *common, "--draft", str(draft), "--content-selection", str(selection)]
    review = runner.invoke(app, args)
    assert review.exit_code == 0, review.output
    decisions = tmp_path / "content-decisions.json"
    decisions.write_text(json.dumps(decisions_for(json.loads(review.stdout))))
    return [*args, "--decisions", str(decisions), "--confirm-decisions"]


def test_installed_decisions_preserve_pending_records_and_do_not_write(
    content_decision_args: list[str], tmp_path: Path
) -> None:
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    result = subprocess.run(
        [sys.executable, "-m", "resumeforge", *content_decision_args],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["status"] == "section_content_approved_by_user"
    assert data["scope"] == "selected_section_content_only" and not data["rendering_authorized"]
    assert all(
        i["review_status"] == "pending_review"
        for s in data["review"]["document"]["sections"]
        for i in s["items"]
    )
    assert data["review"]["findings"] and "alex@example.com" not in result.stdout
    assert before == {p: p.read_bytes() for p in tmp_path.iterdir()}


@pytest.mark.parametrize(
    "mode", ["partial", "reject", "uncertain", "no_passage", "no_ack", "not_used"]
)
def test_unresolved_decisions_keep_reports_pending(
    content_decision_args: list[str], mode: str
) -> None:
    args = content_decision_args
    path = Path(args[args.index("--decisions") + 1])
    choices = json.loads(path.read_text())
    if mode == "partial":
        choices["items"] = []
    elif mode == "reject":
        choices["items"][0]["decision"] = "reject"
    elif mode in ("uncertain", "not_used"):
        choices["items"][0]["context_disposition"] = mode
    else:
        choices["items"][0][
            "source_passages" if mode == "no_passage" else "acknowledged_findings"
        ] = []
    path.write_text(json.dumps(choices))
    with patch("socket.socket", side_effect=AssertionError("Offline")):
        result = runner.invoke(app, args)
    assert result.exit_code == 3, result.output
    data = json.loads(result.stdout)
    assert data["status"] == ("has_rejections" if mode == "reject" else "needs_review")
    assert data["review"]["document"]["sections"][0]["items"][0]["text"] == "Python"


@pytest.mark.parametrize("mode", ["no_flag", "no_file", "no_review"])
def test_confirmation_usage_errors_precede_reads(
    content_decision_args: list[str], mode: str
) -> None:
    args = content_decision_args.copy()
    if mode == "no_flag":
        args.remove("--confirm-decisions")
    elif mode == "no_review":
        args.remove("--confirm-review")
    else:
        index = args.index("--decisions")
        del args[index : index + 2]
    with patch("resumeforge.cli.load_job", side_effect=AssertionError("No reads")):
        result = runner.invoke(app, args)
    assert result.exit_code == 2 and result.stdout == ""


@pytest.mark.parametrize(
    "mode", ["malformed", "stale", "wrong_ref", "wrong_passage", "missing_file", "output_limit"]
)
def test_invalid_decisions_fail_without_partial_json_or_disclosure(
    content_decision_args: list[str], mode: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    args = content_decision_args
    path = Path(args[args.index("--decisions") + 1])
    choices = json.loads(path.read_text())
    if mode == "malformed":
        choices = {"private-invalid": "private-value"}
    elif mode == "stale":
        choices["content_document_sha256"] = "0" * 64
    elif mode == "wrong_ref":
        choices["items"][0]["source_ref"] = "private-unknown"
    elif mode == "wrong_passage":
        choices["items"][0]["source_passages"][0]["source_span"]["text"] = "private-invented"
    elif mode == "missing_file":
        args[args.index("--decisions") + 1] = str(path.with_name("missing.json"))
    else:
        monkeypatch.setattr("resumeforge.resume.content_decisions.MAX_INPUT_BYTES", 4096)
    path.write_text(json.dumps(choices))
    result = runner.invoke(app, args)
    assert result.exit_code == 1 and result.stdout == "" and "private-" not in result.output
    assert "Traceback" not in result.output


def test_invalid_format_fails_before_profile_access(content_decision_args: list[str]) -> None:
    args = content_decision_args
    Path(args[args.index("--decisions") + 1]).write_text('{"private":"invalid"}')
    with patch("resumeforge.cli.load_profile", side_effect=AssertionError("No profile read")):
        result = runner.invoke(app, args)
    assert result.exit_code == 1 and result.stdout == ""


def test_assembly_uses_independent_content_confirmation_and_retains_items(
    content_decision_args: list[str], sample_path: Path
) -> None:
    args = content_decision_args.copy()
    args[0] = "assemble-resume"
    args[args.index("--decisions")] = "--content-decisions"
    args[args.index("--confirm-decisions")] = "--confirm-content-decisions"
    args += [
        "--metadata-selection",
        str(sample_path.parents[1] / "metadata/backend_intern.fields.json"),
    ]
    pending = runner.invoke(app, args)
    assert pending.exit_code == 3, pending.output
    report = json.loads(pending.stdout)
    assert report["content_attestations"]["status"] == "section_content_approved_by_user"
    assert report["document"]["schema_version"] == 2
    assert [s["items"][0]["text"] for s in report["document"]["sections"] if s["items"]] == [
        "Python",
        "Databases",
    ]
    assert all(i["code"] != "unscoped_section_unresolved" for i in report["issues"])
    assert any(i["code"] == "bullet_decision_pending" for i in report["issues"])
    args.remove("--confirm-content-decisions")
    with patch("resumeforge.cli.load_job", side_effect=AssertionError("No reads")):
        invalid = runner.invoke(app, args)
    assert invalid.exit_code == 2 and invalid.stdout == ""


def test_assembly_decisions_require_content_selection_before_io(
    content_decision_args: list[str], sample_path: Path
) -> None:
    args = content_decision_args.copy()
    args[0] = "assemble-resume"
    args[args.index("--decisions")] = "--content-decisions"
    args[args.index("--confirm-decisions")] = "--confirm-content-decisions"
    index = args.index("--content-selection")
    del args[index : index + 2]
    args += [
        "--metadata-selection",
        str(sample_path.parents[1] / "metadata/backend_intern.fields.json"),
    ]
    with patch("resumeforge.cli.load_job", side_effect=AssertionError("No reads")):
        result = runner.invoke(app, args)
    assert result.exit_code == 2 and result.stdout == ""
