from __future__ import annotations

import copy
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

from pptx import Presentation
from pptx.util import Inches, Pt

from deck_generator.core import DeckError, read_json, resolve_build_paths, resolve_inside, write_json
from deck_generator.deck import verify_pptx
from deck_generator.deck.builder import render_deck
from deck_generator.deck.theme import CODE_SHAPE_NAME
from deck_generator.spec import load_brief, load_sources, validate_outline


class _FailureRecorder:

    def __init__(self):
        self.cases: list[dict] = []

    def expect_rejection(self, case: str, action: Callable[[], object], expected: str, remedy: str,
                         corrected: Callable[[], dict]) -> None:
        """Record what the check reported, then run the same check on the corrected input."""
        try:
            action()
        except (DeckError, ValueError) as e:
            if expected not in str(e):
                raise
            self.cases.append({"case": case, "rejected": str(e), "remedy": remedy,
                               "after_fix": {"status": "passed", **corrected()}})
            return
        raise AssertionError(f"Unexpected pass: {case}")


def _without_level(outline: dict, level: int) -> dict:
    broken = copy.deepcopy(outline)
    for slide in broken["slides"]:
        if slide["level"] == level:
            slide.update(level=2, kind="mechanism", content=[["StateGraph", "רשומה"]] * 3,
                         code="", depends_on="", snippet="", mode="", input="", expected="")
    return broken


def _with_field(outline: dict, index: int, field: str, value: object) -> dict:
    broken = copy.deepcopy(outline)
    broken["slides"][index][field] = value
    return broken


def _damaged_copy(deck: Path, target: Path, case: str) -> Path:
    presentation = Presentation(str(deck))
    slide = next(s for s in presentation.slides if any(sh.name == CODE_SHAPE_NAME for sh in s.shapes))
    shape = next(sh for sh in slide.shapes if sh.name == CODE_SHAPE_NAME)
    paragraph = shape.text_frame.paragraphs[0]
    if case == "Out-of-bounds shape":
        shape.left = Inches(12)
    elif case == "Wrong code direction":
        paragraph._p.get_or_add_pPr().set("rtl", "1")
    elif case == "Tiny font":
        paragraph.runs[0].font.size = Pt(8)
    else:
        slide.notes_slide.notes_text_frame.clear()
    presentation.save(str(target))
    return target


def run_failure_cases(outline_path: Path, deck_path: Path) -> dict:
    """Inject known faults into temporary copies and record what each check caught."""
    brief, sources = load_brief(), load_sources()
    outline = read_json(outline_path)
    slides = validate_outline(outline, brief, sources)
    recorder = _FailureRecorder()

    def check(data: dict) -> Callable[[], object]:
        return lambda: validate_outline(data, brief, sources)

    def valid_spec() -> dict:
        restored = validate_outline(outline, brief, sources)
        return {"slides": len(restored), "levels": sorted({slide.level for slide in restored if slide.level})}

    recorder.expect_rejection("Missing level 3 at constant count", check(_without_level(outline, 3)),
                              "Missing content for level 3", "Restore the missing mechanism, code and result slides.",
                              valid_spec)
    with TemporaryDirectory() as folder:
        root = Path(folder)
        write_json(root / "outline.json", outline)

        def valid_output() -> dict:
            _, target = resolve_build_paths(root, "outline.json", "deck.pptx")
            return {"output": target.name, "inside_run_folder": target.is_relative_to(root.resolve())}

        def rebuilt_deck() -> dict:
            render_deck(slides, sources, root / "rebuilt.pptx")
            return verify_pptx(root / "rebuilt.pptx", slides)

        for name in ("../escape.pptx", "C:\\escape.pptx", "/tmp/escape.pptx", "dir/escape.pptx", "bad.pdf"):
            recorder.expect_rejection(f"Output path outside the run folder: {name}",
                                      lambda n=name: resolve_build_paths(root, "outline.json", n),
                                      "Unsafe output name", "Use a .pptx file name inside the run directory.",
                                      valid_output)
        recorder.expect_rejection("Input path traversal", lambda: resolve_inside(root, "../outside.json"),
                                  "Relative path required", "Use only a local JSON spec.",
                                  lambda: {"input": resolve_inside(root, "outline.json").name})
        for case, field, value, expected in [
            ("Duplicate id", "id", outline["slides"][0]["id"], "Duplicate id"),
            ("Unknown source", "sources", ["BAD"], "Unknown source"),
            ("Short notes", "notes", "קצר מדי", "20"),
            ("Placeholder", "title", "שקופית TODO", "Unfinished"),
            ("Layout budget exceeded in spec", "content", [["תווית ארוכה מדי לשקופית", "הסבר"]] * 3, "Layout budget"),
        ]:
            recorder.expect_rejection(case, check(_with_field(outline, 1, field, value)), expected,
                                      "Correct the spec before building.", valid_spec)
        code_index = next(i for i, s in enumerate(outline["slides"]) if s["kind"] == "code")
        recorder.expect_rejection("Python syntax", check(_with_field(outline, code_index, "code", "if (")),
                                  "Invalid Python syntax", "Use only the reviewed snippet catalog.",
                                  valid_spec)
        for case, expected in [("Out-of-bounds shape", "out of bounds"), ("Wrong code direction", "LTR"),
                               ("Tiny font", "font"), ("Lost notes", "notes mismatch")]:
            damaged = _damaged_copy(deck_path, root / "damaged.pptx", case)
            recorder.expect_rejection(case, lambda d=damaged: verify_pptx(d, slides), expected,
                                      "Reject the damaged file and rebuild from the verified spec.", rebuilt_deck)
    return {"injected_failures": recorder.cases, "rejected": len(recorder.cases),
            "original_rechecked": verify_pptx(deck_path, slides)}
