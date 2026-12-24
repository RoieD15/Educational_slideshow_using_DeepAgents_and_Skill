from __future__ import annotations

from uuid import uuid4

from lxml import etree
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.presentation import Presentation
from pptx.slide import Slide as PptxSlide
from pptx.text.text import _Paragraph
from pptx.util import Inches, Pt

from deck_generator.deck.theme import (
    BODY_FONT, CODE_KEYWORD_PREFIXES, CODE_SHAPE_NAME, COURSE_NAME, DARK_KINDS, DEPENDENCY_LABEL, FAINT, GOLD, GRAY, GREEN, INK,
    LINE_SPACING, MINT, MONO_FONT, NAVY, PAPER, SECTION_LABELS, TABLE_BORDER, TABLE_HIGHLIGHT, TITLE_SHAPE_NAME,
    WHITE, rgb,
)
from deck_generator.spec import HEBREW_LETTER, LEVEL_APIS, LEVEL_NAMES, Slide, Source

_BLANK_LAYOUT = 6


def _is_hebrew(text: str) -> bool:
    return bool(HEBREW_LETTER.search(text))


def write_paragraph(paragraph: _Paragraph, text: str, size: float, color: str, bold: bool = False,
                    rtl: bool = True, mono: bool = False, url: str | None = None) -> None:
    paragraph.alignment = PP_ALIGN.RIGHT if rtl else PP_ALIGN.LEFT
    paragraph._p.get_or_add_pPr().set("rtl", "1" if rtl else "0")
    paragraph.space_before = paragraph.space_after = Pt(0)
    paragraph.line_spacing = LINE_SPACING
    run = paragraph.add_run()
    run.text = text
    if url:
        run.hyperlink.address = url
    font = run.font
    font.name = MONO_FONT if mono else BODY_FONT
    font.size, font.bold, font.color.rgb = Pt(size), bold, rgb(color)
    properties = run._r.get_or_add_rPr()
    properties.set("lang", "he-IL" if rtl else "en-US")
    # complex-script typeface, so Hebrew glyphs use the same font
    etree.SubElement(properties, qn("a:cs"), typeface=font.name)


def add_text_box(slide: PptxSlide, name: str, box: tuple[float, float, float, float], text: str, size: float,
                 color: str = INK, bold: bool = False, rtl: bool = True, mono: bool = False,
                 url: str | None = None):
    shape = slide.shapes.add_textbox(*map(Inches, box))
    shape.name = name
    frame = shape.text_frame
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.word_wrap = not mono
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    for index, line in enumerate(text.split("\n")):
        paragraph = frame.add_paragraph() if index else frame.paragraphs[0]
        is_keyword = name == CODE_SHAPE_NAME and line.strip().startswith(CODE_KEYWORD_PREFIXES)
        write_paragraph(paragraph, line, size, MINT if is_keyword else color, bold, rtl, mono, url)
    return shape


def _add_cover(slide: PptxSlide, spec: Slide, foreground: str) -> None:
    add_text_box(slide, "Course", (.65, .63, 12, .45), COURSE_NAME, 19, MINT, True)
    add_text_box(slide, TITLE_SHAPE_NAME, (.55, 1.47, 12.1, 1.2), spec.title, 47, foreground, True)
    add_text_box(slide, "Subtitle", (.65, 2.82, 12, .85), spec.content[0][0], 25, foreground)
    for index, api in enumerate(LEVEL_APIS.values()):
        add_text_box(slide, f"API {index}", (.75 + index * .45, 4.04 + index * .64, 8.8, .53),
                     f"0{index + 1}  {api}", 21, GOLD if index == 3 else MINT, True, False, True)


def _add_frame(slide: PptxSlide, spec: Slide, number: int, foreground: str, accent: str, secondary: str) -> None:
    label = f"רמה {spec.level}   /   {LEVEL_NAMES[spec.level]}" if spec.level else SECTION_LABELS[spec.kind]
    add_text_box(slide, "Section", (6.1, .29, 6.6, .37), label, 16, accent, True)
    add_text_box(slide, TITLE_SHAPE_NAME, (.59, .77, 12.11, .85), spec.title, 34, foreground, True)
    add_text_box(slide, "References", (.62, 6.91, 11.1, .32), "  /  ".join(spec.sources), 12, secondary,
                 False, False, True)
    page = add_text_box(slide, "Page", (11.96, 6.91, .73, .32), str(number), 13, secondary, True, False)
    # turn the run into a slide-number field so viewers renumber it
    run = page.text_frame.paragraphs[0].runs[0]._r
    run.tag = qn("a:fld")
    run.set("type", "slidenum")
    run.set("id", "{" + str(uuid4()).upper() + "}")


def _add_comparison(slide: PptxSlide, spec: Slide) -> None:
    shape = slide.shapes.add_table(5, 4, Inches(.55), Inches(1.84), Inches(12.22), Inches(4.76))
    shape.name = "Comparison"
    table = shape.table
    table.first_row = table.horz_banding = False
    for column, width in zip(table.columns, (3.43, 3.27, 3.48, 2.04)):
        column.width = Inches(width)
    # the spec lists cells in reading order (right to left); the table stores them left to right
    for row_index, row in enumerate(spec.content):
        for column_index, value in enumerate(reversed(row)):
            cell = table.cell(row_index, column_index)
            cell.fill.solid()
            is_header = row_index == 0
            is_level_column = column_index == 3
            cell.fill.fore_color.rgb = rgb(NAVY if is_header else (TABLE_HIGHLIGHT if is_level_column else WHITE))
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = cell.margin_right = Inches(.11)
            properties = cell._tc.get_or_add_tcPr()
            for side in ("L", "R", "T", "B"):
                line = etree.SubElement(properties, qn("a:ln" + side), w="10000")
                etree.SubElement(etree.SubElement(line, qn("a:solidFill")), qn("a:srgbClr"), val=TABLE_BORDER)
            english = not _is_hebrew(value)
            write_paragraph(cell.text_frame.paragraphs[0], value, 16 if english else 18,
                            WHITE if is_header else INK, is_header or is_level_column, not english, english)


def _add_diagram(slide: PptxSlide, spec: Slide, foreground: str) -> None:
    for index, (title, action) in enumerate(spec.content):
        x = 10.18 - 3.14 * index
        add_text_box(slide, f"Node {index}", (x, 2.94, 2.52, .68), title, 23, MINT, True)
        add_text_box(slide, f"Action {index}", (x - .1, 3.85, 2.62, 1.08), action, 19, foreground)
        if index < len(spec.content) - 1:
            add_text_box(slide, f"Edge {index}", (x - .6, 2.95, .58, .66), "←", 26, GOLD, True, False)


def _add_code(slide: PptxSlide, spec: Slide, foreground: str) -> None:
    add_text_box(slide, CODE_SHAPE_NAME, (.52, 1.87, 8.14, 4.8), spec.code, 16.5, foreground, False, False, True)
    mode_label = "בדיקה מקומית" if spec.mode == "local" else "המחשה עם מודל"
    output_label = "פלט שנמדד" if spec.mode == "local" else "פלט צפוי"
    details = [("קלט", spec.input), (output_label, spec.expected), (mode_label, spec.content[0][0])]
    for index, (label, detail) in enumerate(details):
        y = 1.88 + index * 1.63
        add_text_box(slide, f"Key {index}", (8.89, y, 3.81, .37), label, 16, GOLD, True)
        add_text_box(slide, f"Value {index}", (8.85, y + .39, 3.85, 1.16), detail, 17, foreground,
                     rtl=_is_hebrew(detail))


def _add_rows(slide: PptxSlide, spec: Slide, foreground: str, accent: str) -> None:
    for index, (label, detail) in enumerate(spec.content):
        y = 1.91 + index * 1.59
        english = not _is_hebrew(label)
        add_text_box(slide, f"Key {index}", (9.26, y, 3.44, 1.24), label, 17 if english else 21, accent, True,
                     not english, english)
        add_text_box(slide, f"Value {index}", (.63, y, 8.24, 1.24), detail, 21, foreground, rtl=_is_hebrew(detail))


def _add_notes(slide: PptxSlide, spec: Slide, sources: dict[str, Source]) -> None:
    frame = slide.notes_slide.notes_text_frame
    frame.clear()
    write_paragraph(frame.paragraphs[0], spec.notes, 14, INK)
    if spec.depends_on:
        write_paragraph(frame.add_paragraph(), f"{DEPENDENCY_LABEL} {spec.depends_on}", 12, INK)
    for source_id in spec.sources:
        source = sources[source_id]
        url = source.url if source.url.startswith("https:") else None
        write_paragraph(frame.add_paragraph(), f"[{source_id}] {source.title}", 12, GREEN,
                        rtl=_is_hebrew(source.title), url=url)


def add_slide(presentation: Presentation, spec: Slide, number: int, sources: dict[str, Source]) -> None:
    slide = presentation.slides.add_slide(presentation.slide_layouts[_BLANK_LAYOUT])
    dark = spec.kind in DARK_KINDS
    foreground, accent, secondary = (WHITE, MINT, FAINT) if dark else (INK, GREEN, GRAY)
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(NAVY if dark else PAPER)
    if spec.kind == "cover":
        _add_cover(slide, spec, foreground)
    else:
        _add_frame(slide, spec, number, foreground, accent, secondary)
        if spec.kind == "comparison":
            _add_comparison(slide, spec)
        elif spec.kind == "diagram":
            _add_diagram(slide, spec, foreground)
        elif spec.kind == "code":
            _add_code(slide, spec, foreground)
        else:
            _add_rows(slide, spec, foreground, accent)
    _add_notes(slide, spec, sources)
