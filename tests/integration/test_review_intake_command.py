"""Installed guided intake stays read-only, private and separate from facts/decisions."""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from resumeforge.cli import app

pytestmark = pytest.mark.integration
runner = CliRunner()


@pytest.fixture
def intake_args(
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
    return [
        "review-intake",
        *common,
        "--draft",
        str(draft),
        "--content-selection",
        str(sample_path.parents[1] / "content/backend_intern.content.json"),
    ]


def answer_file(args: list[str]) -> Path:
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    template = json.loads(result.stdout)["answer_template"]
    for answer in template["answers"]:
        answer.update(
            disposition="answered", text="Fictional user answer under supervision; not verified."
        )
    path = Path(args[args.index("--profile") + 1]).with_name("answers.json")
    path.write_text(json.dumps(template))
    return path


def test_installed_blank_template_is_pending_and_read_only(
    intake_args: list[str], tmp_path: Path
) -> None:
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    result = subprocess.run(
        [sys.executable, "-m", "resumeforge", *intake_args],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "needs_user_answers" and len(report["responses"]) == 6
    assert all(a["disposition"] is a["text"] is None for a in report["answer_template"]["answers"])
    assert all(not r["verified"] and not r["response_received"] for r in report["responses"])
    assert not report["rendering_authorized"] and not report["profile_write_authorized"]
    assert "alex@example.com" not in result.stdout and "Alex Example" not in result.stdout
    assert before == {p: p.read_bytes() for p in tmp_path.iterdir()}


def test_installed_answers_are_verbatim_pending_and_cannot_change_profile(
    intake_args: list[str], tmp_path: Path
) -> None:
    path = answer_file(intake_args)
    data = json.loads(path.read_text())
    text = "  Évaluated in class; unsure of 99% impact.\nPRIVATE_ANSWER_SENTINEL@example.invalid  "
    data["answers"][0]["text"] = text
    data["answers"][1].update(disposition="uncertain", text=None)
    path.write_text(json.dumps(data))
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "resumeforge",
            *intake_args,
            "--answers",
            str(path),
            "--confirm-answers",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "pending_source_review"
    assert report["responses"][0]["text"] == text and report["responses"][0]["answer_sha256"]
    assert report["findings"][0]["code"] == "uncertain_response"
    assert all(
        not r["verified"] and r["review_status"] == "pending_source_review"
        for r in report["responses"]
    )
    assert all(a["disposition"] is a["text"] is None for a in report["answer_template"]["answers"])
    assert "PRIVATE_ANSWER_SENTINEL" not in result.stderr
    assert before == {p: p.read_bytes() for p in tmp_path.iterdir()}


@pytest.mark.parametrize("mode", ["no_review", "no_confirmation", "confirmation_without_file"])
def test_usage_gates_precede_reads(intake_args: list[str], mode: str) -> None:
    args = intake_args.copy()
    if mode == "no_review":
        args.remove("--confirm-review")
    elif mode == "no_confirmation":
        args += ["--answers", "absent.json"]
    else:
        args += ["--confirm-answers"]
    with (
        patch("resumeforge.cli.load_job", side_effect=AssertionError("No source reads")),
        patch("resumeforge.cli.load_profile", side_effect=AssertionError("No profile reads")),
    ):
        result = runner.invoke(app, args)
    assert result.exit_code == 2 and result.stdout == ""


@pytest.mark.parametrize(
    "option",
    ["--profile", "--job", "--requirements", "--selection", "--draft", "--content-selection"],
)
def test_all_six_paths_are_explicit_before_io(intake_args: list[str], option: str) -> None:
    args = intake_args.copy()
    index = args.index(option)
    del args[index : index + 2]
    with patch("resumeforge.cli.load_job", side_effect=AssertionError("No reads")):
        result = runner.invoke(app, args)
    assert result.exit_code == 2 and result.stdout == ""


@pytest.mark.parametrize(
    "mode",
    [
        "malformed",
        "unknown_ref",
        "wrong_binding",
        "self_verified",
        "blank_template",
        "envelope",
        "missing_file",
        "stale_source",
        "output_limit",
    ],
)
def test_invalid_answers_fail_without_partial_json_or_private_errors(
    intake_args: list[str], mode: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = answer_file(intake_args)
    data = json.loads(path.read_text())
    args = [*intake_args, "--answers", str(path), "--confirm-answers"]
    if mode == "malformed":
        data = {"private-invalid": "private-value"}
    elif mode == "unknown_ref":
        data["answers"][0]["source_ref"] = "skills.private_unknown.0"
    elif mode == "wrong_binding":
        data["content_document_sha256"] = "0" * 64
    elif mode == "self_verified":
        data["answers"][0]["verified"] = True
    elif mode == "blank_template":
        data = json.loads(runner.invoke(app, intake_args).stdout)["answer_template"]
    elif mode == "envelope":
        data = json.loads(runner.invoke(app, intake_args).stdout)
    elif mode == "missing_file":
        args[args.index("--answers") + 1] = str(path.with_name("absent.json"))
    elif mode == "stale_source":
        profile = Path(args[args.index("--profile") + 1])
        profile.write_text(profile.read_text().replace("Alex Example", "private-new-name"))
    else:
        monkeypatch.setattr("resumeforge.resume.intake.MAX_INPUT_BYTES", 4096)
    path.write_text(json.dumps(data))
    result = runner.invoke(app, args)
    assert result.exit_code == 1 and result.stdout == ""
    assert "private-" not in result.output and "private_unknown" not in result.output
    assert "Traceback" not in result.output


def test_bad_answer_format_precedes_profile_access(intake_args: list[str], tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text('{"private":"invalid"}')
    with patch("resumeforge.cli.load_profile", side_effect=AssertionError("No profile read")):
        result = runner.invoke(app, [*intake_args, "--answers", str(path), "--confirm-answers"])
    assert result.exit_code == 1 and result.stdout == ""


def test_intake_is_offline_and_answers_do_not_enter_content_decisions(
    intake_args: list[str],
) -> None:
    path = answer_file(intake_args)
    with (
        patch("socket.socket", side_effect=AssertionError("Offline")),
        patch("resumeforge.cli.OllamaProvider", side_effect=AssertionError("No model")),
    ):
        result = runner.invoke(app, [*intake_args, "--answers", str(path), "--confirm-answers"])
    assert result.exit_code == 0, result.output
    args = intake_args.copy()
    args[0] = "review-content"
    rejected = runner.invoke(app, [*args, "--decisions", str(path), "--confirm-decisions"])
    assert rejected.exit_code == 1 and rejected.stdout == ""
    inspected = runner.invoke(app, args)
    assert inspected.exit_code == 0
    assert all(
        i["review_status"] == "pending_review"
        for s in json.loads(inspected.stdout)["document"]["sections"]
        for i in s["items"]
    )


def test_conflicted_plan_keeps_answers_pending(intake_args: list[str]) -> None:
    args = intake_args
    profile = Path(args[args.index("--profile") + 1])
    profile.write_text(
        profile.read_text().replace("min_bullets_per_entry: 0", "min_bullets_per_entry: 1")
    )
    seed = runner.invoke(app, ["review-resume", *args[1 : args.index("--draft")]])
    assert seed.exit_code == 3
    Path(args[args.index("--draft") + 1]).write_text(
        json.dumps(json.loads(seed.stdout)["document"])
    )
    result = runner.invoke(app, args)
    assert result.exit_code == 3
    report = json.loads(result.stdout)
    assert report["status"] == "blocked_by_plan" and report["responses"]
    assert all(not r["verified"] for r in report["responses"])


def test_submitted_answers_never_clear_assembly_blockers(
    intake_args: list[str], sample_path: Path
) -> None:
    args = intake_args.copy()
    args[0] = "assemble-resume"
    args += [
        "--metadata-selection",
        str(sample_path.parents[1] / "metadata/backend_intern.fields.json"),
    ]
    before = runner.invoke(app, args)
    assert before.exit_code == 3, before.output
    path = answer_file(intake_args)
    submitted = runner.invoke(app, [*intake_args, "--answers", str(path), "--confirm-answers"])
    assert submitted.exit_code == 0, submitted.output
    after = runner.invoke(app, args)
    assert after.exit_code == 3 and after.stdout == before.stdout
    report = json.loads(after.stdout)
    assert any(i["code"] == "content_decision_pending" for i in report["issues"])
    assert not report["rendering_authorized"]


@pytest.mark.parametrize(
    "option", ["--provider", "--model", "--decisions", "--confirm-decisions", "--write-profile"]
)
def test_no_inference_approval_or_writer_options(intake_args: list[str], option: str) -> None:
    result = runner.invoke(app, [*intake_args, option])
    assert result.exit_code == 2
