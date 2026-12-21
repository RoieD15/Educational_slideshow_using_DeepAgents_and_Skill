"""Offline acceptance, including damage to real PPTX files in a temporary folder."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from pptx import Presentation
from pptx.util import Inches, Pt

from builder import verify_pptx
from contract import inside, names, read, validate, write
from run import ATTEMPT, verify
from smoke import smoke


def negative_cases():
    results = []
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        original = ATTEMPT / "deck.pptx"
        data = read(ATTEMPT / "outline.json")
        slides = validate(data)

        def reject(case, action, error, fix):
            try:
                action()
            except ValueError as exc:
                if error not in str(exc):
                    raise
                results.append(dict(case=case, rejected=str(exc), remedy=fix))
            else:
                raise AssertionError(f"Unexpected pass: {case}")

        missing = read(ATTEMPT / "outline.json")
        for s in missing["slides"]:
            if s["level"] == 3:
                s.update(level=2, kind="mechanism", content=[["StateGraph", "רשומה"]]*3,
                         code="", snippet="", mode="", input="", expected="")
        reject("Missing level 3 at constant count", lambda: validate(missing), "level 3",
               "Restore the missing mechanism, code and result slides.")
        write(root / "outline.json", data)
        reject("Output path traversal", lambda: names(root, "outline.json", "../escape.pptx"),
               "Unsafe output", "Use a basename inside the run directory.")
        for value in ("C:\\escape.pptx", "/tmp/escape.pptx", "dir/escape.pptx", "bad.pdf"):
            reject("Invalid output " + value, lambda v=value: names(root, "outline.json", v),
                   "Unsafe output", "Restrict output to a .pptx basename.")
        reject("Input traversal", lambda: inside(root, "../outside.json"), "Relative path",
               "Use only a local JSON spec.")
        for case, field, val, expected in [
            ("Duplicate id", "id", data["slides"][0]["id"], "Duplicate id"),
            ("Unknown source", "sources", ["BAD"], "Unknown source"),
            ("Short notes", "notes", "קצר מדי", "20"),
            ("Placeholder", "title", "שקופית TODO", "Unfinished"),
        ]:
            broken = read(ATTEMPT / "outline.json")
            broken["slides"][1][field] = val
            reject(case, lambda: validate(broken), expected, "Correct the spec before building.")
        invalid = read(ATTEMPT / "outline.json")
        invalid["slides"][4]["code"] = "if ("
        reject("Python syntax", lambda: validate(invalid), "Invalid Python syntax",
               "Reject executable text outside the reviewed snippet catalog.")
        for case, error in [("Out-of-bounds shape", "out of bounds"), ("Wrong code direction", "LTR"),
                            ("Tiny font", "font"), ("Lost notes", "notes mismatch")]:
            prs = Presentation(original)
            slide = prs.slides[4]
            shape = next(s for s in slide.shapes if s.name == "Python")
            p = shape.text_frame.paragraphs[0]
            if case == "Out-of-bounds shape":
                shape.left = Inches(12)
            elif case == "Wrong code direction":
                p._p.get_or_add_pPr().set("rtl", "1")
            elif case == "Tiny font":
                p.runs[0].font.size = Pt(8)
            else:
                slide.notes_slide.notes_text_frame.clear()
            damaged = root / "damaged.pptx"
            prs.save(damaged)
            reject(case, lambda: verify_pptx(damaged, slides), error,
                   "Reject the damaged file and rebuild from the verified spec.")
        result = verify_pptx(original, slides)
        return dict(injected_failures=results, rejected=len(results), original_rechecked=result)


class DeckTests(unittest.TestCase):
    def test_smoke(self):
        self.assertEqual(smoke()["slides"], 1)

    def test_negative_cases(self):
        self.assertEqual(negative_cases()["rejected"], 16)

    def test_artifacts_and_trace(self):
        self.assertEqual(verify()["slides"], 23)

    def test_symlink_escape(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp) / "base"
            home.mkdir()
            try:
                (home / "link").symlink_to(tmp, target_is_directory=True)
            except OSError:
                self.skipTest("OS does not permit creation of a test symlink")
            with self.assertRaisesRegex(ValueError, "Outside"):
                inside(home, "link/output.pptx")


if __name__ == "__main__":
    unittest.main()
