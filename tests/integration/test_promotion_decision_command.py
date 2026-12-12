"""Installed promotion permission remains separate from profile mutation and resume approvals."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from test_intake_decision_command import decision_args as decision_args
from test_prepare_sources_command import preparation_args as preparation_args
from typer.testing import CliRunner

from resumeforge.cli import app

pytestmark = pytest.mark.integration
runner = CliRunner()


def choices_for(report: dict[str, Any]) -> dict[str, Any]:
    doc = report["document"]
    return {
        "schema_version": 1,
        "promotion_version": "source-promotion-decisions-v1",
        "preparation_version": doc["preparation_version"],
        "plan_sha256": doc["plan_sha256"],
        "preparation_document_sha256": report["document_sha256"],
        "mappings_model_sha256": doc["mappings_model_sha256"],
        "source_decisions_model_sha256": doc["source_decisions_model_sha256"],
        "additions": [
            {
                "accomplishment_id": i["mapping"]["accomplishment_id"],
                "decision": "approve_addition",
                "reason": "Synthetic user permission, not verification.",
                "statement_confirmed": True,
                "parent_relationship_confirmed": True,
            }
            for i in doc["items"]
        ],
    }


@pytest.fixture
def promotion_args(preparation_args: list[str], tmp_path: Path) -> list[str]:
    result = runner.invoke(app, preparation_args)
    assert result.exit_code == 0, result.output
    path = tmp_path / "promotion-decisions.json"
    path.write_text(json.dumps(choices_for(json.loads(result.stdout))))
    return [*preparation_args, "--promotion-decisions", str(path), "--confirm-promotion-decisions"]


def test_installed_permission_preserves_full_pending_sources_and_files(
    promotion_args: list[str], tmp_path: Path
) -> None:
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    process = subprocess.run(
        [sys.executable, "-m", "resumeforge", *promotion_args],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert process.returncode == 0, process.stderr
    report = json.loads(process.stdout)
    assert (
        report["status"] == "profile_additions_approved_by_user" and report["promotion_authorized"]
    )
    assert not report["profile_write_authorized"] and not report["claim_use_authorized"]
    assert not report["rendering_authorized"]
    assert all(a["addition_authorized"] for a in report["additions"])
    assert all(
        not i["proposal"]["verified"] and i["proposal"]["completion_status"] == "unknown"
        for i in report["review"]["document"]["items"]
    )
    assert "alex@example.com" not in process.stdout and "Alex Example" not in process.stdout
    assert before == {p: p.read_bytes() for p in tmp_path.iterdir()}


@pytest.mark.parametrize(
    "mode", ["file_without_confirmation", "confirmation_without_file", "no_source_confirmation"]
)
def test_option_gates_precede_any_read(promotion_args: list[str], mode: str) -> None:
    args = promotion_args.copy()
    if mode == "file_without_confirmation":
        args.remove("--confirm-promotion-decisions")
    elif mode == "confirmation_without_file":
        index = args.index("--promotion-decisions")
        del args[index : index + 2]
    else:
        args.remove("--confirm-source-decisions")
    with patch("resumeforge.cli.load_job", side_effect=AssertionError("No reads")):
        result = runner.invoke(app, args)
    assert result.exit_code == 2 and result.stdout == ""


@pytest.mark.parametrize(
    "mode", ["partial", "empty", "reject", "needs_revision", "statement", "parent"]
)
def test_incomplete_or_rejected_permission_is_retained(
    promotion_args: list[str], mode: str
) -> None:
    path = Path(promotion_args[promotion_args.index("--promotion-decisions") + 1])
    data = json.loads(path.read_text())
    if mode in ("partial", "empty"):
        data["additions"] = data["additions"][:1] if mode == "partial" else []
    elif mode in ("reject", "needs_revision"):
        data["additions"][0]["decision"] = mode
    else:
        data["additions"][0][
            "statement_confirmed" if mode == "statement" else "parent_relationship_confirmed"
        ] = False
    path.write_text(json.dumps(data))
    result = runner.invoke(app, promotion_args)
    assert result.exit_code == 3, result.output
    report = json.loads(result.stdout)
    assert report["status"] == ("has_rejections" if mode == "reject" else "needs_review")
    assert not report["promotion_authorized"] and not report["profile_write_authorized"]
    assert len(report["review"]["document"]["items"]) == 2


@pytest.mark.parametrize(
    "mode", ["malformed", "stale", "unknown", "changed_mapping", "receipt", "missing_file", "limit"]
)
def test_invalid_promotions_fail_without_partial_json_or_private_errors(
    promotion_args: list[str], mode: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = Path(promotion_args[promotion_args.index("--promotion-decisions") + 1])
    data = json.loads(path.read_text())
    if mode == "malformed":
        data = {"private-extra": "private-value"}
    elif mode == "stale":
        data["preparation_document_sha256"] = "0" * 64
    elif mode == "unknown":
        data["additions"][0]["accomplishment_id"] = "acc_private_unknown"
    elif mode == "changed_mapping":
        mappings = Path(promotion_args[promotion_args.index("--mappings") + 1])
        choices = json.loads(mappings.read_text())
        choices["mappings"][0]["reason"] += "private-new-reason"
        mappings.write_text(json.dumps(choices))
    elif mode == "receipt":
        accepted = runner.invoke(app, promotion_args)
        assert accepted.exit_code == 0
        data = json.loads(accepted.stdout)
    elif mode == "missing_file":
        path.unlink()
    else:
        monkeypatch.setattr("resumeforge.resume.promotion.MAX_INPUT_BYTES", 4096)
    if mode != "missing_file":
        path.write_text(json.dumps(data))
    result = runner.invoke(app, promotion_args)
    assert result.exit_code == 1 and result.stdout == ""
    assert "private-" not in result.output and "private_unknown" not in result.output
    assert "Traceback" not in result.output


def test_malformed_promotion_format_precedes_profile_access(promotion_args: list[str]) -> None:
    Path(promotion_args[promotion_args.index("--promotion-decisions") + 1]).write_text(
        '{"private":"invalid"}'
    )
    with patch("resumeforge.cli.load_profile", side_effect=AssertionError("No private read")):
        result = runner.invoke(app, promotion_args)
    assert result.exit_code == 1 and result.stdout == ""


def test_promotion_permission_is_offline_and_does_not_clear_assembly(
    promotion_args: list[str], sample_path: Path
) -> None:
    args = promotion_args[: promotion_args.index("--answers")]
    args[0] = "assemble-resume"
    args += [
        "--metadata-selection",
        str(sample_path.parents[1] / "metadata/backend_intern.fields.json"),
    ]
    before = runner.invoke(app, args)
    assert before.exit_code == 3
    with (
        patch("socket.socket", side_effect=AssertionError("Offline")),
        patch("resumeforge.cli.OllamaProvider", side_effect=AssertionError("No inference")),
    ):
        accepted = runner.invoke(app, promotion_args)
    assert accepted.exit_code == 0
    after = runner.invoke(app, args)
    assert after.exit_code == 3 and before.stdout == after.stdout
