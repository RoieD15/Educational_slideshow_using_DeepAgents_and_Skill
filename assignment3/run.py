"""CLI and notebook entry points. Both offline actions avoid importing the agent."""
import argparse
import hashlib
import json
import re
import shutil
from collections import Counter
from uuid import uuid4

import pymupdf
from dotenv import load_dotenv
from pptx import Presentation

from builder import build_deck, text_frames, verify_pdf, verify_pptx
from contract import ROOT, SKILL, WORK, inside, read, require, validate, write

SAVED = ROOT / "submission"
ATTEMPT = SAVED / "attempt-1"


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(folder):
    slides = validate(read(folder / "outline.json"))
    pptx, pdf = folder / "deck.pptx", folder / "deck.pdf"
    result = verify_pptx(pptx, slides)
    if pdf.exists():
        result["pdf"] = verify_pdf(pdf, slides)
    ppt = Presentation(pptx)
    for n, slide in enumerate(ppt.slides, 1):
        shapes = list(slide.shapes)
        for j, a in enumerate(shapes):
            for b in shapes[j+1:]:
                dx = min(a.left+a.width, b.left+b.width) - max(a.left, b.left)
                dy = min(a.top+a.height, b.top+b.height) - max(a.top, b.top)
                require(min(dx, dy) < 100, f"{n}: overlap {a.name} / {b.name}")
    if pdf.exists():
        # Hebrew can appear in visual or logical order in a PDF text layer.
        def characters(text):
            return Counter(re.findall(r"[א-תa-zA-Z0-9]", text))

        with pymupdf.open(pdf) as doc:
            for n, (sl, page) in enumerate(zip(ppt.slides, doc), 1):
                text = " ".join(tf.text for _, tf in text_frames(sl))
                require(characters(text) == characters(page.get_text()), f"{n}: PDF text mismatch")
        result["pdf"]["matching_character_counts"] = True
    result["non_overlapping_shapes"] = True
    result["content_per_level"] = {str(n): sum(s.level == n for s in slides) for n in range(1, 5)}
    result["notes_word_range"] = [f(len(s.notes.split()) for s in slides) for f in (min, max)]
    return result


def verify():
    report = read(SAVED / "run.json")
    events = [json.loads(line) for line in (SAVED / "trace.jsonl").read_text("utf-8").splitlines()]
    actions = [e["action"] for e in events]
    order = ["start", "preflight", "read_file", "write_outline", "check_outline", "build_deck", "acceptance", "end"]
    require([actions.index(a) for a in order] == sorted(actions.index(a) for a in order), "Trace order")
    require(report["status"] == "passed" and events[-1]["status"] == "passed", "Unsuccessful run")
    require(actions.count("model") == report["model_calls"] <= events[0]["max_model_calls"], "Model budget")
    require(actions.count("build_deck") == report["builds"] <= 3, "Build budget")
    require(checksum(ROOT / "brief.json") == events[0]["brief_sha256"], "Brief changed")
    require(checksum(WORK / SKILL[1:]) == events[actions.index("read_file")]["sha256"], "Skill changed")
    require(checksum(SAVED / "outline.json") == checksum(ATTEMPT / "outline.json") ==
            events[actions.index("build_deck")]["sha256"], "Outline changed")
    for fmt in ("pptx", "pdf"):
        require(checksum(ATTEMPT / f"deck.{fmt}") == report[f"{fmt}_sha256"] ==
                events[-1][f"{fmt}_sha256"], f"Different {fmt} bytes")
    return dict(status="passed", trace_and_hashes=True, **audit(ATTEMPT))


def rebuild(pdf=True):
    load_dotenv(ROOT / ".env", override=False)
    require(not WORK.is_symlink(), "Unexpected workspace symlink")
    new = inside(WORK, "rebuilds/" + uuid4().hex[:12])
    new.mkdir(parents=True)
    shutil.copyfile(SAVED / "outline.json", new / "outline.json")
    result = build_deck("outline.json", "deck.pptx", root=new, pdf=pdf)
    result["path"] = str((new / "deck.pptx").relative_to(ROOT))
    result["checks"] = audit(new)
    write(new / "checks.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("verify", "rebuild", "generate"))
    parser.add_argument("--pptx-only", action="store_true")
    args = parser.parse_args()
    if args.action == "generate":
        from agent import generate
        outcome = generate()
    elif args.action == "verify":
        outcome = verify()
    else:
        outcome = rebuild(not args.pptx_only)
    print(json.dumps(outcome, ensure_ascii=False, indent=2))
    raise SystemExit(outcome["status"] != "passed")
