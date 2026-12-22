from __future__ import annotations

import json
import shutil
from pathlib import Path
from uuid import uuid4

from deck_generator.const import (
    BASE_DIR, BRIEF_FILE, DECK_FILE_NAME, EXPORT_PDF, MAX_BUILDS, OUTLINE_FILE_NAME, REBUILDS_DIR_NAME,
    RUNS_DIR_NAME, SKILL_VIRTUAL_PATH, SUBMISSION_DIR, WORKSPACE_DIR,
)
from deck_generator.core import BuildError, PathError, ensure, read_json, resolve_inside, sha256_file, write_json
from deck_generator.deck import PdfExporter, audit_deck, build_deck
from deck_generator.logging_utils import get_logger
from deck_generator.spec import load_brief, load_sources, validate_outline

logger = get_logger(__name__)

_TRACE_ORDER = ["start", "preflight", "read_file", "write_outline", "check_outline", "build_deck", "acceptance", "end"]


def submitted_attempt(submission: Path = SUBMISSION_DIR) -> Path:
    """The attempt folder of the passing build, as named in run.json."""
    return submission / Path(read_json(submission / "run.json")["path"]).parent


def audit_folder(folder: Path) -> dict:
    slides = validate_outline(read_json(folder / OUTLINE_FILE_NAME), load_brief(), load_sources())
    pdf = (folder / DECK_FILE_NAME).with_suffix(".pdf")
    return audit_deck(folder / DECK_FILE_NAME, pdf if pdf.exists() else None, slides)


def verify_submission(submission: Path = SUBMISSION_DIR) -> dict:
    """Check the submitted run end to end: trace order, budgets, input hashes, file hashes, then the deck itself."""
    report = read_json(submission / "run.json")
    events = [json.loads(line) for line in (submission / "trace.jsonl").read_text("utf-8").splitlines()]
    actions = [event["action"] for event in events]
    ensure(all(action in actions for action in _TRACE_ORDER), "Trace is missing a required step", BuildError)
    first_seen = [actions.index(action) for action in _TRACE_ORDER]
    ensure(first_seen == sorted(first_seen), "Trace order", BuildError)
    ensure(report["status"] == "passed" and events[-1]["status"] == "passed", "Unsuccessful run", BuildError)
    ensure(actions.count("model") == report["model_calls"] <= events[0]["max_model_calls"], "Model budget",
           BuildError)
    ensure(actions.count("build_deck") == report["builds"] <= MAX_BUILDS, "Build budget", BuildError)
    ensure(sha256_file(BRIEF_FILE) == events[0]["brief_sha256"], "Brief changed", BuildError)
    skill = resolve_inside(WORKSPACE_DIR, SKILL_VIRTUAL_PATH.lstrip("/"))
    ensure(sha256_file(skill) == events[actions.index("read_file")]["sha256"], "Skill changed", BuildError)
    attempt = submitted_attempt(submission)
    last_build = [event for event in events if event["action"] == "build_deck"][-1]
    ensure(sha256_file(submission / OUTLINE_FILE_NAME) == sha256_file(attempt / OUTLINE_FILE_NAME)
           == last_build["sha256"], "Outline changed", BuildError)
    for suffix in ("pptx", "pdf"):
        key = f"{suffix}_sha256"
        if key in report:
            ensure(sha256_file(attempt / f"deck.{suffix}") == report[key] == events[-1][key],
                   f"Different {suffix} bytes", BuildError)
    return {"status": "passed", "trace_and_hashes": True, "attempt": attempt.name, **audit_folder(attempt)}


def rebuild_from_submission(export_pdf: bool = EXPORT_PDF, submission: Path = SUBMISSION_DIR,
                            workspace: Path = WORKSPACE_DIR) -> dict:
    """Rebuild the deck from the submitted outline without any model; submission/ is never touched."""
    ensure(not workspace.is_symlink(), "Unexpected workspace symlink", PathError)
    folder = resolve_inside(workspace, f"{REBUILDS_DIR_NAME}/{uuid4().hex[:12]}")
    folder.mkdir(parents=True)
    shutil.copyfile(submission / OUTLINE_FILE_NAME, folder / OUTLINE_FILE_NAME)
    result = build_deck(OUTLINE_FILE_NAME, DECK_FILE_NAME, root=folder, brief=load_brief(), sources=load_sources(),
                        exporter=PdfExporter() if export_pdf else None)
    deck = folder / DECK_FILE_NAME
    result["path"] = str(deck.relative_to(BASE_DIR) if deck.is_relative_to(BASE_DIR) else deck)
    result["checks"] = audit_folder(folder)
    write_json(folder / "checks.json", result)
    logger.info("Rebuilt deck from submission.", extra={"extra_data": {"folder": folder.name}})
    return result


def promote_run(run_name: str, submission: Path = SUBMISSION_DIR, workspace: Path = WORKSPACE_DIR) -> Path:
    """Copy a passed run (outline, trace, run.json and every attempt) into submission/."""
    run_folder = resolve_inside(workspace, f"{RUNS_DIR_NAME}/{run_name}")
    ensure(read_json(run_folder / "run.json")["status"] == "passed", "Only a passed run can be submitted", BuildError)
    if submission.exists():
        shutil.rmtree(submission)
    shutil.copytree(run_folder, submission)
    logger.info("Promoted run to submission.", extra={"extra_data": {"run": run_name}})
    return submission


def latest_passed_run(workspace: Path = WORKSPACE_DIR) -> str | None:
    runs = sorted((workspace / RUNS_DIR_NAME).glob("*/run.json"), key=lambda path: path.stat().st_mtime)
    passed = [path.parent.name for path in runs if read_json(path)["status"] == "passed"]
    return passed[-1] if passed else None
