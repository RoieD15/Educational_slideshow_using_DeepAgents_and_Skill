import json
import shutil

import pytest

from deck_generator.core import BuildError, write_json
from deck_generator.submission import latest_passed_run, promote_run, rebuild_from_submission, verify_submission


def _fake_run(workspace, name, status):
    folder = workspace / "runs" / name
    folder.mkdir(parents=True)
    write_json(folder / "run.json", {"status": status})
    return folder


def test_promote_refuses_failed_run(tmp_path):
    _fake_run(tmp_path, "abc", "failed")
    with pytest.raises(BuildError, match="passed run"):
        promote_run("abc", submission=tmp_path / "submission", workspace=tmp_path)


def test_promote_copies_run(tmp_path):
    _fake_run(tmp_path, "abc", "passed")
    assert (promote_run("abc", submission=tmp_path / "sub", workspace=tmp_path) / "run.json").is_file()


def test_latest_passed_run_skips_failures(tmp_path):
    _fake_run(tmp_path, "good", "passed")
    _fake_run(tmp_path, "bad", "failed")
    assert latest_passed_run(tmp_path) == "good"


def test_rebuild_from_outline(tmp_path, built_deck):
    submission = tmp_path / "submission"
    submission.mkdir()
    shutil.copyfile(built_deck / "outline.json", submission / "outline.json")
    result = rebuild_from_submission(export_pdf=False, submission=submission, workspace=tmp_path / "workspace")
    assert result["checks"]["slides"] == 23


def test_verify_rejects_failed_run(tmp_path):
    write_json(tmp_path / "run.json", {"status": "failed", "path": "attempt-1/deck.pptx"})
    (tmp_path / "trace.jsonl").write_text(json.dumps({"action": "start"}) + "\n", encoding="utf-8")
    with pytest.raises(BuildError, match="Trace"):
        verify_submission(tmp_path)
