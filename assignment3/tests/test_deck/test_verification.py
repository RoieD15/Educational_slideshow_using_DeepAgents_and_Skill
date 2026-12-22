from collections.abc import Callable

import pytest
from pptx import Presentation
from pptx.util import Inches, Pt

from deck_generator.core import BuildError
from deck_generator.deck import audit_deck, verify_pptx

_CODE_SLIDE_INDEX = 4


def _code_paragraph(slide):
    shape = next(s for s in slide.shapes if s.name == "Python")
    return shape, shape.text_frame.paragraphs[0]


def _move_code_off_slide(slide):
    _code_paragraph(slide)[0].left = Inches(12)


def _flip_code_direction(slide):
    _code_paragraph(slide)[1]._p.get_or_add_pPr().set("rtl", "1")


def _shrink_font(slide):
    _code_paragraph(slide)[1].runs[0].font.size = Pt(8)


def _drop_notes(slide):
    slide.notes_slide.notes_text_frame.clear()


def _damage(source, target, change: Callable) -> None:
    presentation = Presentation(str(source))
    change(presentation.slides[_CODE_SLIDE_INDEX])
    presentation.save(str(target))


def test_built_deck_passes_verification(built_deck, slides):
    assert verify_pptx(built_deck / "deck.pptx", slides)["bounds"] is True


@pytest.mark.parametrize(("change", "message"), [
    (_move_code_off_slide, "out of bounds"),
    (_flip_code_direction, "LTR"),
    (_shrink_font, "font"),
    (_drop_notes, "notes mismatch"),
])
def test_damaged_deck_rejected(built_deck, slides, tmp_path, change, message):
    damaged = tmp_path / "damaged.pptx"
    _damage(built_deck / "deck.pptx", damaged, change)
    with pytest.raises(BuildError, match=message):
        verify_pptx(damaged, slides)


def test_audit_finds_no_overlap(built_deck, slides):
    assert audit_deck(built_deck / "deck.pptx", None, slides)["non_overlapping_shapes"] is True


def test_pdf_text_matches_pptx(built_deck_with_pdf, slides):
    pdf = built_deck_with_pdf / "deck.pdf"
    assert audit_deck(built_deck_with_pdf / "deck.pptx", pdf, slides)["pdf"]["matching_character_counts"] is True
