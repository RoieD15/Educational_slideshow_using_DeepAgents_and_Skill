from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

import pymupdf
from pptx import Presentation
from pptx.enum.text import PP_ALIGN
from pptx.slide import Slide as PptxSlide
from pptx.text.text import TextFrame

from deck_generator.const import MIN_CODE_FONT_PT, MIN_FONT_PT
from deck_generator.core import BuildError, ensure
from deck_generator.deck.theme import CODE_SHAPE_NAME, MONO_FONT, TITLE_SHAPE_NAME
from deck_generator.spec import HEBREW_LETTER, Slide

# shapes may touch, but overlapping by more than this many EMU (~0.0001 in) counts as a clash
_OVERLAP_TOLERANCE_EMU = 100
_MIN_HEBREW_LETTERS_PER_PAGE = 10


def text_frames(slide: PptxSlide) -> Iterator[tuple[str, TextFrame]]:
    for shape in slide.shapes:
        if shape.has_table:
            for row in shape.table.rows:
                for cell in row.cells:
                    yield shape.name, cell.text_frame
        elif shape.has_text_frame:
            yield shape.name, shape.text_frame


def verify_pptx(path: Path, slides: list[Slide]) -> dict:
    """Reopen the saved file and compare it with the spec; never trust the in-memory build."""
    ensure(path.is_file() and path.stat().st_size, "Missing PPTX", BuildError)
    presentation = Presentation(str(path))
    ensure(len(presentation.slides) == len(slides), "PPTX slide count", BuildError)
    min_font = 100.0
    for number, (slide, spec) in enumerate(zip(presentation.slides, slides), 1):
        _check_content(number, slide, spec)
        _check_bounds(number, slide, presentation.slide_width, presentation.slide_height)
        min_font = min(min_font, _check_text_direction_and_fonts(number, slide))
    return {"slides": len(slides), "notes": len(slides), "minimum_pt": min_font, "titles_content_code": True,
            "bounds": True, "rtl_ltr": True}


def _check_content(number: int, slide: PptxSlide, spec: Slide) -> None:
    ensure(slide.has_notes_slide, f"{number}: missing notes", BuildError)
    notes = slide.notes_slide.notes_text_frame.text
    ensure(notes.strip() and notes.splitlines()[0] == spec.notes
           and all(f"[{source}]" in notes for source in spec.sources), f"{number}: notes mismatch", BuildError)
    ensure(spec.depends_on in notes, f"{number}: code dependency missing from notes", BuildError)
    frames = list(text_frames(slide))
    titles = [frame.text for name, frame in frames if name == TITLE_SHAPE_NAME]
    ensure(titles == [spec.title], f"{number}: title mismatch", BuildError)
    texts = [frame.text for _, frame in frames]
    ensure(all(cell in texts for row in spec.content for cell in row), f"{number}: missing body", BuildError)
    if spec.code:
        ensure(all(value in texts for value in (spec.code, spec.input, spec.expected)), f"{number}: code mismatch",
               BuildError)


def _check_bounds(number: int, slide: PptxSlide, width: int, height: int) -> None:
    for shape in slide.shapes:
        ensure(0 <= shape.left and 0 <= shape.top and shape.left + shape.width <= width
               and shape.top + shape.height <= height, f"{number}: out of bounds {shape.name}", BuildError)


def _check_text_direction_and_fonts(number: int, slide: PptxSlide) -> float:
    min_font = 100.0
    for name, frame in text_frames(slide):
        for paragraph in frame.paragraphs:
            if not paragraph.text:
                continue
            rtl = paragraph._p.get_or_add_pPr().get("rtl")
            if HEBREW_LETTER.search(paragraph.text):
                ensure(rtl == "1" and paragraph.alignment == PP_ALIGN.RIGHT, f"{number}: RTL {name}", BuildError)
            if name == CODE_SHAPE_NAME:
                ensure(rtl == "0" and paragraph.alignment == PP_ALIGN.LEFT, f"{number}: LTR", BuildError)
            for run in paragraph.runs:
                size = run.font.size.pt
                min_font = min(min_font, size)
                ensure(size >= MIN_FONT_PT, f"{number}: font < {MIN_FONT_PT}", BuildError)
                if name == CODE_SHAPE_NAME:
                    ensure(run.font.name == MONO_FONT and size >= MIN_CODE_FONT_PT, f"{number}: Python typeface",
                           BuildError)
    return min_font


def verify_pdf(path: Path, slides: list[Slide]) -> dict:
    ensure(path.is_file(), "No PDF", BuildError)
    with pymupdf.open(path) as pdf:
        ensure(len(pdf) == len(slides), "PDF page count", BuildError)
        for number, (page, spec) in enumerate(zip(pdf, slides), 1):
            text = page.get_text()
            ensure(len(HEBREW_LETTER.findall(text)) > _MIN_HEBREW_LETTERS_PER_PAGE, f"{number}: no Hebrew in PDF",
                   BuildError)
            if spec.code:
                flat = re.sub(r"\s+", "", text)
                for line in spec.code.splitlines():
                    ensure(re.sub(r"\s+", "", line) in flat, f"{number}: missing rendered Python line", BuildError)
            for block in page.get_text("blocks"):
                ensure(page.rect.contains(pymupdf.Rect(block[:4])), f"{number}: rendered text outside page",
                       BuildError)
    return {"pages": len(slides), "rendered_python": True, "page_bounds": True, "visual_review": "required"}


def _character_counts(text: str) -> Counter:
    # PDF text layers may store Hebrew in visual or logical order, so compare counts, not sequences
    return Counter(re.findall(r"[א-תa-zA-Z0-9]", text))


def audit_deck(pptx: Path, pdf: Path | None, slides: list[Slide]) -> dict:
    """Full offline acceptance: file checks, shape overlap, and PDF text matching the PPTX."""
    result = verify_pptx(pptx, slides)
    presentation = Presentation(str(pptx))
    for number, slide in enumerate(presentation.slides, 1):
        shapes = list(slide.shapes)
        for index, first in enumerate(shapes):
            for second in shapes[index + 1:]:
                overlap_x = min(first.left + first.width, second.left + second.width) - max(first.left, second.left)
                overlap_y = min(first.top + first.height, second.top + second.height) - max(first.top, second.top)
                ensure(min(overlap_x, overlap_y) < _OVERLAP_TOLERANCE_EMU,
                       f"{number}: overlap {first.name} / {second.name}", BuildError)
    result["non_overlapping_shapes"] = True
    if pdf and pdf.exists():
        result["pdf"] = verify_pdf(pdf, slides)
        with pymupdf.open(pdf) as document:
            for number, (slide, page) in enumerate(zip(presentation.slides, document), 1):
                text = " ".join(frame.text for _, frame in text_frames(slide))
                ensure(_character_counts(text) == _character_counts(page.get_text()), f"{number}: PDF text mismatch",
                       BuildError)
        result["pdf"]["matching_character_counts"] = True
    result["content_per_level"] = {str(level): sum(s.level == level for s in slides) for level in range(1, 5)}
    note_words = [len(s.notes.split()) for s in slides]
    result["notes_word_range"] = [min(note_words), max(note_words)]
    return result
