from __future__ import annotations

from pptx.dml.color import RGBColor

NAVY = "112940"
PAPER = "F8F8F3"
INK = "122D45"
GREEN = "006C61"
MINT = "7EE6C1"
FAINT = "BCD0DE"
GOLD = "FFCC72"
GRAY = "425B6D"
WHITE = "FFFFFF"
TABLE_HIGHLIGHT = "E4F1EC"
TABLE_BORDER = "CADBD8"

BODY_FONT = "Arial"
MONO_FONT = "Courier New"
LINE_SPACING = 1.11

DEPENDENCY_LABEL = "הקוד נשען על הגדרות קודמות:"
COURSE_NAME = "בינה מלאכותית מבוססת סוכנים"
SECTION_LABELS = {
    "goals": "מטרות הלימוד", "diagram": "ארכיטקטורה", "comparison": "השוואה", "choice": "בחירת רמת הפשטה",
    "skill": "הוראות לסוכן", "process": "תהליך היצירה", "checks": "בדיקות קבלה", "summary": "סיכום",
    "sources": "מקורות", "example": "קטלוג הקורסים",
}
DARK_KINDS = {"cover", "code", "diagram", "summary"}
CODE_KEYWORD_PREFIXES = ("@", "def ", "for ", "if ")
CODE_SHAPE_NAME = "Python"
TITLE_SHAPE_NAME = "Title"


def rgb(hex_code: str) -> RGBColor:
    return RGBColor.from_string(hex_code)
