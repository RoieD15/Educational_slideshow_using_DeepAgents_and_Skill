from __future__ import annotations

import shutil
import threading
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from deck_generator.const import (
    BRIEF_FILE, DECK_FILE_NAME, MAX_BUILDS, MAX_MODEL_CALLS, MAX_SLIDES_PER_WRITE, OUTLINE_FILE_NAME, RUNS_DIR_NAME,
    SKILL_VIRTUAL_PATH, WORKSPACE_DIR,
)
from deck_generator.core import BudgetError, PathError, ensure, read_json, resolve_inside, sha256_file, write_json
from deck_generator.deck import PdfExporter, build_deck
from deck_generator.agent.errors import safe_error
from deck_generator.agent.trace import TraceLog
from deck_generator.logging_utils import get_logger
from deck_generator.spec import Brief, Source, lecture_order, load_brief, load_sources, normalize_slide, validate_outline


class GenerationSession:
    """State of one generation run: outline revisions, budgets, build attempts and the trace."""

    def __init__(self, model_label: str, workspace: Path = WORKSPACE_DIR, brief: Brief | None = None,
                 sources: dict[str, Source] | None = None, exporter: PdfExporter | None = None,
                 builder=build_deck):
        self._logger = get_logger(self.__class__.__name__)
        ensure(not workspace.is_symlink(), "Workspace cannot be a symlink", PathError)
        self.folder = resolve_inside(workspace, f"{RUNS_DIR_NAME}/{uuid4().hex[:12]}")
        self.folder.mkdir(parents=True)
        self.outline_path = self.folder / OUTLINE_FILE_NAME
        self.trace = TraceLog(self.folder / "trace.jsonl")
        self.lock = threading.RLock()
        self._brief = brief or load_brief()
        self._sources = sources or load_sources()
        self._exporter = exporter
        self._builder = builder
        self.model_calls = 0
        self.builds = 0
        self.revision = 0
        self.skill_read = False
        self.done = False
        self._validated_sha: str | None = None
        self._last_result: dict = {"status": "failed", "error": "No successful build"}
        self.trace.event("start", model=model_label, max_model_calls=MAX_MODEL_CALLS, max_builds=MAX_BUILDS,
                         evaluator_calls=0, brief_sha256=sha256_file(BRIEF_FILE))
        self._logger.info("Generation session started.", extra={"extra_data": {"run": self.folder.name}})

    @property
    def can_continue(self) -> bool:
        return not self.done and self.builds < MAX_BUILDS

    def count_model_call(self) -> None:
        ensure(self.model_calls < MAX_MODEL_CALLS, "Model call limit reached", BudgetError)
        self.model_calls += 1
        self.trace.event("model", number=self.model_calls)

    def mark_skill_read(self, skill_sha256: str) -> None:
        self.skill_read = True
        self.trace.event("read_file", path=SKILL_VIRTUAL_PATH, complete=True, sha256=skill_sha256)

    def write_outline(self, slides: list[dict], reason: str = "") -> dict:
        ensure(self.skill_read and self.can_continue, "Read skill first or stop at limit")
        ensure(1 <= len(slides) <= MAX_SLIDES_PER_WRITE, f"Send 1–{MAX_SLIDES_PER_WRITE} slides")
        ensure(not self.builds or reason.strip(), "Explain the repair")
        by_id = {slide["id"]: slide for slide in self._saved_slides()}
        batch = self._normalize_batch(slides)
        ids = [slide["id"] for slide in batch]
        ensure(len(set(ids)) == len(ids), "Duplicate slide in batch")
        by_id.update((slide["id"], slide) for slide in batch)
        ensure(len(by_id) <= self._brief.slide_count, "Too many slides")
        write_json(self.outline_path, {"slides": lecture_order(list(by_id.values()))})
        self.revision += 1
        self._validated_sha = None
        self.trace.event("write_outline", file=self.outline_path.name, ids=ids, revision=self.revision,
                         count=len(by_id), reason=reason[:200], sha256=sha256_file(self.outline_path))
        return {"status": "saved", "count": len(by_id), "ids": ids}

    def check_outline(self) -> dict:
        ensure(self.outline_path.exists(), "Missing outline")
        slides = validate_outline(read_json(self.outline_path), self._brief, self._sources)
        self._validated_sha = sha256_file(self.outline_path)
        self.trace.event("check_outline", status="passed", count=len(slides), sha256=self._validated_sha)
        return {"status": "passed", "count": len(slides)}

    def build_deck(self, spec_path: str, output_name: str) -> dict:
        ensure(self.skill_read and self.can_continue, "No more builds", BudgetError)
        ensure(spec_path == OUTLINE_FILE_NAME and output_name == DECK_FILE_NAME,
               f"Use {OUTLINE_FILE_NAME} and {DECK_FILE_NAME}")
        ensure(self._validated_sha and self._validated_sha == sha256_file(self.outline_path),
               "Run check_outline on the current revision")
        self.builds += 1
        attempt = self.folder / f"attempt-{self.builds}"
        attempt.mkdir()
        shutil.copyfile(self.outline_path, attempt / spec_path)
        self.trace.event("build_deck", attempt=self.builds, spec=spec_path, sha256=self._validated_sha,
                         output=output_name, changed_ids=self._changed_ids())
        try:
            result = self._builder(spec_path, output_name, root=attempt, brief=self._brief, sources=self._sources,
                                   exporter=self._exporter)
            result["path"] = f"{attempt.name}/{output_name}"
            result["pptx_sha256"] = sha256_file(attempt / output_name)
            pdf = (attempt / output_name).with_suffix(".pdf")
            if pdf.exists():
                result["pdf_sha256"] = sha256_file(pdf)
            self.done = True
        except Exception as e:
            result = {"status": "failed", "error": safe_error(e)}
        self._validated_sha = None
        self._last_result = result
        write_json(attempt / "checks.json", result)
        self.trace.event("acceptance", attempt=self.builds, **result)
        self._logger.info("Build attempt finished.", extra={"extra_data": {"attempt": self.builds,
                                                                           "status": result["status"]}})
        return result

    def finish(self, error: str | None = None) -> dict:
        result = dict(self._last_result, model_calls=self.model_calls, evaluator_calls=0, builds=self.builds,
                      skill_read=self.skill_read, run=self.folder.name)
        if error:
            result.update(status="failed", error=error)
        if not self.done or not self.skill_read:
            result["status"] = "failed"
        self.trace.event("end", **result)
        write_json(self.folder / "run.json", result)
        self._logger.info("Generation session finished.", extra={"extra_data": {"status": result["status"]}})
        return result

    def _normalize_batch(self, slides: list[dict]) -> list[dict]:
        batch, problems = [], []
        for number, slide in enumerate(slides, 1):
            try:
                batch.append(normalize_slide(slide))
            except ValidationError as e:
                reasons = "; ".join(f"{'.'.join(map(str, item['loc']))} {item['msg']}".strip()
                                    for item in e.errors(include_input=False))
                problems.append(f"{slide.get('id', f'slide {number}')}: {reasons}")
            unknown = sorted(set(slide.get("sources", [])) - set(self._brief.allowed_sources))
            if unknown:
                problems.append(f"{slide.get('id', f'slide {number}')}: unknown sources {unknown}, "
                                f"use only {self._brief.allowed_sources}")
        # raised as our own error type because the tool node blanks out pydantic errors
        ensure(not problems, "Nothing saved. Fix and resend the batch. " + " | ".join(problems))
        return batch

    def _saved_slides(self) -> list[dict]:
        return read_json(self.outline_path)["slides"] if self.outline_path.exists() else []

    def _changed_ids(self) -> list[str]:
        if self.builds <= 1:
            return [slide["id"] for slide in self._saved_slides()]
        previous = read_json(self.folder / f"attempt-{self.builds - 1}" / OUTLINE_FILE_NAME)["slides"]
        return [slide["id"] for slide in self._saved_slides() if slide not in previous]
