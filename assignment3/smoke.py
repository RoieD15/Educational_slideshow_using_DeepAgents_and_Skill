"""Run before generation. No outline, credentials or language model needed."""
from pathlib import Path
from tempfile import TemporaryDirectory
from pptx import Presentation
from pptx.util import Inches

from builder import W, H, add_slide, verify_pptx
from contract import Slide, sources


def smoke():
    slide = Slide(id="sample", title="בדיקת כלי הקטלוג", level=0, kind="example",
                  content=[["קורס", "קוד הקורס הוא AI101"], ["דרישה", "הקורס דורש ידע בפייתון"], ["בדיקה", "פותחים מחדש את הקובץ"]],
                  notes="בדיקה קצרה זו מוודאת שהמחולל יודע לשמור קובץ אמיתי ולקרוא את תוכנו בחזרה לפני שמתחילים ריצה מלאה של הסוכן עם מודל שפה.",
                  sources=["CLASS"])
    with TemporaryDirectory() as folder:
        path = Path(folder) / "sample.pptx"
        prs = Presentation()
        prs.slide_width, prs.slide_height = Inches(W), Inches(H)
        add_slide(prs, slide, 1, sources())
        prs.save(path)
        return verify_pptx(path, [slide])


if __name__ == "__main__":
    print(smoke())
