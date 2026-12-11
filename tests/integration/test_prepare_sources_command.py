"""Installed source proposals require independent inputs/consent and cannot alter the profile."""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from test_intake_decision_command import decision_args as decision_args
from typer.testing import CliRunner

from resumeforge.cli import app

pytestmark = pytest.mark.integration
runner = CliRunner()


@pytest.fixture
def preparation_args(decision_args: list[str], tmp_path: Path) -> list[str]:
    reviewed = runner.invoke(app, decision_args)
    assert reviewed.exit_code == 0, reviewed.output
    report = json.loads(reviewed.stdout)
    mappings = {k: v for k, v in report["review"]["answer_template"].items() if k != "answers"}
    mappings.update(
        preparation_version="source-preparation-v1",
        source_decision_version=report["decision_version"],
        answers_model_sha256=report["review"]["answers_model_sha256"],
        source_decisions_model_sha256=report["decisions_model_sha256"],
        mappings=[
            {
                "source_ref": r["source_ref"],
                "question_index": r["question_index"],
                "answer_sha256": r["answer_sha256"],
                "entry_id": "edu_example",
                "accomplishment_id": f"acc_prepared_{index}",
                "reason": "Explicit fictional parent choice.",
            }
            for index, r in enumerate(report["review"]["responses"][:2])
        ],
    )
    path = tmp_path / "mappings.json"
    path.write_text(json.dumps(mappings))
    args = decision_args.copy()
    args[0] = "prepare-sources"
    args[args.index("--decisions")] = "--source-decisions"
    args[args.index("--confirm-decisions")] = "--confirm-source-decisions"
    return [*args, "--mappings", str(path), "--confirm-mappings"]


def test_installed_pending_proposals_copy_full_answers_without_writes(
    preparation_args: list[str], tmp_path: Path
) -> None:
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    process = subprocess.run(
        [sys.executable, "-m", "resumeforge", *preparation_args],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert process.returncode == 0, process.stderr
    result = json.loads(process.stdout)
    assert result["status"] == "pending_promotion_review" and result["document_sha256"]
    assert not any(
        result[k]
        for k in (
            "promotion_authorized",
            "profile_write_authorized",
            "claim_use_authorized",
            "rendering_authorized",
        )
    )
    items = result["document"]["items"]
    assert len(items) == 2
    for index, item in enumerate(items):
        assert (
            item["proposal"]["statement"] == result["review"]["review"]["responses"][index]["text"]
        )
        assert (
            not item["proposal"]["verified"] and item["proposal"]["completion_status"] == "unknown"
        )
        assert item["proposal"]["technologies"] == item["proposal"]["metrics"] == []
    assert "alex@example.com" not in process.stdout and "Alex Example" not in process.stdout
    assert before == {p: p.read_bytes() for p in tmp_path.iterdir()}


@pytest.mark.parametrize(
    "option",
    ["--confirm-review", "--confirm-answers", "--confirm-source-decisions", "--confirm-mappings"],
)
def test_all_confirmations_precede_any_read(preparation_args: list[str], option: str) -> None:
    args = preparation_args.copy()
    args.remove(option)
    with patch("resumeforge.cli.load_job", side_effect=AssertionError("No source reads")):
        result = runner.invoke(app, args)
    assert result.exit_code == 2 and result.stdout == ""


@pytest.mark.parametrize(
    "option",
    [
        "--profile",
        "--job",
        "--requirements",
        "--selection",
        "--draft",
        "--content-selection",
        "--answers",
        "--source-decisions",
        "--mappings",
    ],
)
def test_all_nine_paths_are_required_before_reads(preparation_args: list[str], option: str) -> None:
    args = preparation_args.copy()
    index = args.index(option)
    del args[index : index + 2]
    with patch("resumeforge.cli.load_job", side_effect=AssertionError("No reads")):
        result = runner.invoke(app, args)
    assert result.exit_code == 2 and result.stdout == ""


@pytest.mark.parametrize(
    "mode",
    ["stale", "unknown_parent", "existing_id", "replacement", "receipt", "missing_file", "limit"],
)
def test_invalid_inputs_never_emit_partial_json_or_private_errors(
    preparation_args: list[str], mode: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = Path(preparation_args[preparation_args.index("--mappings") + 1])
    data = json.loads(path.read_text())
    if mode == "stale":
        data["source_decisions_model_sha256"] = "0" * 64
    elif mode == "unknown_parent":
        data["mappings"][0]["entry_id"] = "exp_private_unknown"
    elif mode == "existing_id":
        data["mappings"][0]["accomplishment_id"] = "acc_api"
    elif mode == "replacement":
        data["mappings"][0]["statement"] = "private-invented-fact"
    elif mode == "receipt":
        inspected = runner.invoke(app, preparation_args)
        assert inspected.exit_code == 0
        data = json.loads(inspected.stdout)
    elif mode == "missing_file":
        path.unlink()
    else:
        monkeypatch.setattr("resumeforge.resume.preparation.MAX_INPUT_BYTES", 4096)
    if mode != "missing_file":
        path.write_text(json.dumps(data))
    result = runner.invoke(app, preparation_args)
    assert result.exit_code == 1 and result.stdout == ""
    assert "private_unknown" not in result.output and "private-" not in result.output
    assert "Traceback" not in result.output


def test_malformed_mappings_precede_profile_reads(preparation_args: list[str]) -> None:
    Path(preparation_args[preparation_args.index("--mappings") + 1]).write_text(
        '{"private":"invalid"}'
    )
    with patch("resumeforge.cli.load_profile", side_effect=AssertionError("No private read")):
        result = runner.invoke(app, preparation_args)
    assert result.exit_code == 1 and result.stdout == ""


@pytest.mark.parametrize("mode", ["empty", "rejected", "revision"])
def test_empty_or_unaccepted_mappings_stay_pending(preparation_args: list[str], mode: str) -> None:
    path = Path(preparation_args[preparation_args.index("--mappings") + 1])
    data = json.loads(path.read_text())
    if mode == "empty":
        data["mappings"] = []
    else:
        decisions = Path(preparation_args[preparation_args.index("--source-decisions") + 1])
        choices = json.loads(decisions.read_text())
        choices["responses"][0]["decision"] = "reject" if mode == "rejected" else "needs_revision"
        decisions.write_text(json.dumps(choices))
        args = preparation_args[: preparation_args.index("--mappings")]
        args[0] = "review-intake"
        args[args.index("--source-decisions")] = "--decisions"
        args[args.index("--confirm-source-decisions")] = "--confirm-decisions"
        reviewed = runner.invoke(app, args)
        assert reviewed.exit_code == 3
        data["source_decisions_model_sha256"] = json.loads(reviewed.stdout)[
            "decisions_model_sha256"
        ]
    path.write_text(json.dumps(data))
    result = runner.invoke(app, preparation_args)
    assert result.exit_code == 3
    report = json.loads(result.stdout)
    assert report["status"] == ("needs_mapping" if mode == "empty" else "needs_source_review")
    if mode != "empty":
        assert report["document"]["items"][0]["proposal"] is None
        assert report["document"]["items"][1]["proposal"] is not None


def test_proposals_are_offline_and_never_clear_assembly_or_approve_content(
    preparation_args: list[str], sample_path: Path
) -> None:
    args = preparation_args[: preparation_args.index("--answers")]
    args[0] = "assemble-resume"
    args += [
        "--metadata-selection",
        str(sample_path.parents[1] / "metadata/backend_intern.fields.json"),
    ]
    before = runner.invoke(app, args)
    assert before.exit_code == 3
    with (
        patch("socket.socket", side_effect=AssertionError("Offline")),
        patch("resumeforge.cli.OllamaProvider", side_effect=AssertionError("No model")),
    ):
        proposed = runner.invoke(app, preparation_args)
    assert proposed.exit_code == 0
    after = runner.invoke(app, args)
    assert after.exit_code == 3 and before.stdout == after.stdout


@pytest.mark.parametrize(
    "option", ["--provider", "--write-profile", "--promote", "--approve", "--decisions"]
)
def test_no_provider_writer_or_promotion_options(preparation_args: list[str], option: str) -> None:
    result = runner.invoke(app, [*preparation_args, option])
    assert result.exit_code == 2
