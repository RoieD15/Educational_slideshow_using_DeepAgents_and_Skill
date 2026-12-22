from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from deck_generator.deck.builder import render_deck
from deck_generator.deck.verification import verify_pptx
from deck_generator.spec import Slide, Source, load_sources

SAMPLE_SLIDE = Slide(
    id="sample", title="בדיקת כלי הקטלוג", level=0, kind="example",
    content=[["קורס", "קוד הקורס הוא AI101"], ["דרישה", "הקורס דורש ידע בפייתון"], ["בדיקה", "פותחים מחדש את הקובץ"]],
    notes="בדיקה קצרה זו מוודאת שהמחולל יודע לשמור קובץ אמיתי ולקרוא את תוכנו בחזרה לפני שמתחילים ריצה מלאה "
          "של הסוכן עם מודל שפה.",
    sources=["CLASS"],
)


def run_smoke_check(sources: dict[str, Source] | None = None) -> dict:
    """Build, save and reopen a one-slide deck before any model call."""
    with TemporaryDirectory() as folder:
        path = Path(folder) / "sample.pptx"
        render_deck([SAMPLE_SLIDE], sources or load_sources(), path)
        return verify_pptx(path, [SAMPLE_SLIDE])
