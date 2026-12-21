"""Multi-slide replacement for the Lab 4 pattern (Ed Donner, MIT).
One Presentation per build. No external templates, shell tools or network.
"""
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4

import pymupdf
from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from contract import API, HE, LEVELS, names, read, require, sources, validate

NAVY, PAPER, INK = "112940", "F8F8F3", "122D45"
GREEN, MINT, FAINT = "006C61", "7EE6C1", "BCD0DE"
GOLD, GRAY = "FFCC72", "425B6D"
MONO = "Courier New"
MIN_PT = 12
W, H = 13 + 1/3, 7.5
LABELS = dict(goals="מטרות הלימוד", diagram="ארכיטקטורה", comparison="השוואה",
              choice="בחירת רמת הפשטה", skill="הוראות לסוכן", process="תהליך היצירה",
              checks="בדיקות קבלה", summary="סיכום", sources="מקורות", example="קטלוג הקורסים")


def rgb(hexcode):
    return RGBColor.from_string(hexcode)


def paragraph(p, text, size, color, bold=False, rtl=True, mono=False, url=None):
    p.alignment = PP_ALIGN.RIGHT if rtl else PP_ALIGN.LEFT
    p._p.get_or_add_pPr().set("rtl", "1" if rtl else "0")
    p.space_before = p.space_after = Pt(0)
    p.line_spacing = 1.11
    r = p.add_run()
    r.text = text
    if url:
        r.hyperlink.address = url
    font = r.font
    font.name = MONO if mono else "Arial"
    font.size, font.bold, font.color.rgb = Pt(size), bold, rgb(color)
    props = r._r.get_or_add_rPr()
    props.set("lang", "he-IL" if rtl else "en-US")
    etree.SubElement(props, qn("a:cs"), typeface=font.name)


def box(slide, name, x, y, w, h, text, pt, color=INK, bold=False, rtl=True, mono=False, url=None):
    sh = slide.shapes.add_textbox(*map(Inches, (x, y, w, h)))
    sh.name = name
    tf = sh.text_frame
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.word_wrap = not mono
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for j, line in enumerate(text.split("\n")):
        p = tf.add_paragraph() if j else tf.paragraphs[0]
        tone = MINT if name == "Python" and line.strip().startswith(("@", "def ", "for ", "if ")) else color
        paragraph(p, line, pt, tone, bold, rtl, mono, url)
    return sh


def comparison(slide, spec):
    table_shape = slide.shapes.add_table(5, 4, Inches(.55), Inches(1.84), Inches(12.22), Inches(4.76))
    table_shape.name = "Comparison"
    t = table_shape.table
    t.first_row = t.horz_banding = False
    # The model supplies logical right-to-left columns. Store physical order explicitly.
    for col, width in zip(t.columns, (3.43, 3.27, 3.48, 2.04)):
        col.width = Inches(width)
    for i, row in enumerate(spec.content):
        for j, value in enumerate(reversed(row)):
            c = t.cell(i, j)
            c.fill.solid()
            c.fill.fore_color.rgb = rgb(NAVY if not i else ("E4F1EC" if j == 3 else "FFFFFF"))
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.margin_left = c.margin_right = Inches(.11)
            props = c._tc.get_or_add_tcPr()
            for side in ("L", "R", "T", "B"):
                ln = etree.SubElement(props, qn("a:ln" + side), w="10000")
                etree.SubElement(etree.SubElement(ln, qn("a:solidFill")), qn("a:srgbClr"), val="CADBD8")
            en = not HE.search(value)
            paragraph(c.text_frame.paragraphs[0], value, 16 if en else 18,
                      "FFFFFF" if not i else INK, not i or j == 3, not en, en)


def add_slide(prs, spec, n, refs):
    sl = prs.slides.add_slide(prs.slide_layouts[6])
    kind, rows = spec.kind, spec.content
    dark = kind in {"cover", "code", "diagram", "summary"}
    fg, accent, secondary = ("FFFFFF", MINT, FAINT) if dark else (INK, GREEN, GRAY)
    sl.background.fill.solid()
    sl.background.fill.fore_color.rgb = rgb(NAVY if dark else PAPER)
    if kind == "cover":
        box(sl, "Course", .65, .63, 12, .45, "בינה מלאכותית מבוססת סוכנים", 19, MINT, True)
        box(sl, "Title", .55, 1.47, 12.1, 1.2, spec.title, 47, fg, True)
        box(sl, "Subtitle", .65, 2.82, 12, .85, rows[0][0], 25, fg)
        for i, api in enumerate(API[1:]):
            box(sl, f"API {i}", .75+i*.45, 4.04+i*.64, 8.8, .53,
                f"0{i+1}  {api}", 21, MINT if i != 3 else GOLD, True, False, True)
    else:
        label = (f"רמה {spec.level}   /   {LEVELS[spec.level]}" if spec.level else LABELS[kind])
        box(sl, "Section", 6.1, .29, 6.6, .37, label, 16, accent, True)
        box(sl, "Title", .59, .77, 12.11, .85, spec.title, 34, fg, True)
        box(sl, "References", .62, 6.91, 11.1, .32, "  /  ".join(spec.sources), 12, secondary, False, False, True)
        page = box(sl, "Page", 11.96, 6.91, .73, .32, str(n), 13, secondary, True, False)
        r = page.text_frame.paragraphs[0].runs[0]._r
        r.tag = qn("a:fld")
        r.set("type", "slidenum")
        r.set("id", "{" + str(uuid4()).upper() + "}")
        if kind == "comparison":
            comparison(sl, spec)
        elif kind == "diagram":
            for i, (title, desc) in enumerate(rows):
                x = 10.18 - 3.14*i
                box(sl, f"Node {i}", x, 2.94, 2.52, .68, title, 23, MINT, True)
                box(sl, f"Action {i}", x-.1, 3.85, 2.62, 1.08, desc, 19, fg)
                if i < 3:
                    box(sl, f"Edge {i}", x-.6, 2.95, .58, .66, "←", 26, GOLD, True, False)
        elif kind == "code":
            box(sl, "Python", .52, 1.87, 8.14, 4.8, spec.code, 16.5, fg, False, False, True)
            mode = "בדיקה מקומית" if spec.mode == "local" else "המחשה עם מודל"
            for i, (lab, detail) in enumerate([("קלט", spec.input), ("פלט צפוי", spec.expected), (mode, rows[0][0])]):
                y = 1.88 + i*1.63
                box(sl, f"Key {i}", 8.89, y, 3.81, .37, lab, 16, GOLD, True)
                box(sl, f"Value {i}", 8.85, y+.39, 3.85, 1.16, detail, 17, fg, rtl=bool(HE.search(detail)))
        else:
            for i, (lab, detail) in enumerate(rows):
                y = 1.91+i*1.59
                en = not HE.search(lab)
                box(sl, f"Key {i}", 9.26, y, 3.44, 1.24, lab, 17 if en else 21,
                    accent, True, not en, en)
                box(sl, f"Value {i}", .63, y, 8.24, 1.24, detail, 21, fg, rtl=bool(HE.search(detail)))
    tf = sl.notes_slide.notes_text_frame
    tf.clear()
    paragraph(tf.paragraphs[0], spec.notes, 14, INK)
    for sid in spec.sources:
        src = refs[sid]
        url = src["url"]
        paragraph(tf.add_paragraph(), f'[{sid}] {src["title"]}', 12, GREEN, rtl=bool(HE.search(src["title"])),
                  url=url if url.startswith("https:") else None)


def text_frames(slide):
    for sh in slide.shapes:
        if sh.has_table:
            for row in sh.table.rows:
                for c in row.cells:
                    yield sh.name, c.text_frame
        elif sh.has_text_frame:
            yield sh.name, sh.text_frame


def verify_pptx(path, slides):
    """Read stored OOXML via a new Presentation, never in-memory build objects."""
    require(path.is_file() and path.stat().st_size, "Missing PPTX")
    prs = Presentation(str(path))
    require(len(prs.slides) == len(slides), "PPTX slide count")
    min_font = 100
    for i, (sl, s) in enumerate(zip(prs.slides, slides), 1):
        require(sl.has_notes_slide, f"{i}: missing notes")
        notes = sl.notes_slide.notes_text_frame.text
        require(notes.strip() and notes.splitlines()[0] == s.notes and all(f"[{k}]" in notes for k in s.sources), f"{i}: notes mismatch")
        frames = list(text_frames(sl))
        require([f.text for name, f in frames if name == "Title"] == [s.title], f"{i}: title mismatch")
        actual = [f.text for name, f in frames]
        require(all(cell in actual for row in s.content for cell in row), f"{i}: missing body")
        if s.code:
            require(all(v in actual for v in (s.code, s.input, s.expected)), f"{i}: code mismatch")
        for sh in sl.shapes:
            require(0 <= sh.left and 0 <= sh.top and sh.left+sh.width <= prs.slide_width and
                    sh.top+sh.height <= prs.slide_height, f"{i}: out of bounds {sh.name}")
        for name, tf in frames:
            for p in tf.paragraphs:
                if not p.text:
                    continue
                rtl = p._p.get_or_add_pPr().get("rtl")
                if HE.search(p.text):
                    require(rtl == "1" and p.alignment == PP_ALIGN.RIGHT, f"{i}: RTL {name}")
                if name == "Python":
                    require(rtl == "0" and p.alignment == PP_ALIGN.LEFT, f"{i}: LTR")
                for run in p.runs:
                    size = run.font.size.pt
                    min_font = min(min_font, size)
                    require(size >= MIN_PT, f"{i}: font < {MIN_PT}")
                    if name == "Python":
                        require(run.font.name == MONO and size >= 16, f"{i}: Python typeface")
    return dict(slides=len(slides), notes=len(slides), minimum_pt=min_font,
                titles_content_code=True, bounds=True, rtl_ltr=True)


def export_pdf(pptx):
    exe = os.getenv("SOFFICE") or shutil.which("soffice") or shutil.which("libreoffice")
    require(exe and Path(exe).is_file(), "Set SOFFICE to the LibreOffice executable")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([exe, "-env:UserInstallation=" + Path(tmp).resolve().as_uri(),
                        "--headless", "--convert-to", "pdf", "--outdir", str(pptx.parent), str(pptx)],
                       timeout=100, check=True, capture_output=True)
    return pptx.with_suffix(".pdf")


def verify_pdf(path, slides):
    require(path.is_file(), "No PDF")
    with pymupdf.open(path) as pdf:
        require(len(pdf) == len(slides), "PDF page count")
        for i, (page, spec) in enumerate(zip(pdf, slides), 1):
            text = page.get_text()
            require(len(HE.findall(text)) > 10, f"{i}: no Hebrew in PDF")
            if spec.code:
                flat = re.sub(r"\s+", "", text)
                for line in spec.code.splitlines():
                    require(re.sub(r"\s+", "", line) in flat, f"{i}: missing rendered Python line")
            for block in page.get_text("blocks"):
                require(page.rect.contains(pymupdf.Rect(block[:4])), f"{i}: rendered text outside page")
    return dict(pages=len(slides), rendered_python=True, page_bounds=True, visual_review="required")


def build_deck(spec_path: str, output_name: str, *, root: Path, pdf=True):
    """All-or-nothing acceptance: no stale file may count as a new build."""
    src, target = names(root, spec_path, output_name)
    slides = validate(read(src))
    refs = sources()
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(W), Inches(H)
    for i, spec in enumerate(slides, 1):
        add_slide(prs, spec, i, refs)
    require(not target.with_suffix(".pdf").exists(), "Existing PDF")
    prs.save(str(target))
    checks = verify_pptx(target, slides)
    if pdf:
        checks["pdf"] = verify_pdf(export_pdf(target), slides)
    return dict(status="passed", path=target.name, slide_count=len(slides), checks=checks)
