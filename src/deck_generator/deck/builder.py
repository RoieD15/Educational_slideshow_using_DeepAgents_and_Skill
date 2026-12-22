from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.util import Inches

from deck_generator.const import SLIDE_HEIGHT_IN, SLIDE_WIDTH_IN
from deck_generator.core import BuildError, ensure, read_json, resolve_build_paths
from deck_generator.deck.export import PdfExporter
from deck_generator.deck.renderer import add_slide
from deck_generator.deck.verification import verify_pdf, verify_pptx
from deck_generator.logging_utils import get_logger
from deck_generator.spec import Brief, Slide, Source, validate_outline

logger = get_logger(__name__)


def new_presentation() -> Presentation:
    presentation = Presentation()
    presentation.slide_width, presentation.slide_height = Inches(SLIDE_WIDTH_IN), Inches(SLIDE_HEIGHT_IN)
    return presentation


def render_deck(slides: list[Slide], sources: dict[str, Source], target: Path) -> None:
    """One Presentation per build: add every slide, then save once."""
    presentation = new_presentation()
    for number, spec in enumerate(slides, 1):
        add_slide(presentation, spec, number, sources)
    presentation.save(str(target))


def build_deck(spec_path: str, output_name: str, *, root: Path, brief: Brief, sources: dict[str, Source],
               exporter: PdfExporter | None = None) -> dict:
    """Validate the spec, build the deck, reopen it and (with an exporter) export and check the PDF."""
    spec, target = resolve_build_paths(root, spec_path, output_name)
    slides = validate_outline(read_json(spec), brief, sources)
    ensure(not target.with_suffix(".pdf").exists(), "Existing PDF", BuildError)
    render_deck(slides, sources, target)
    checks = verify_pptx(target, slides)
    if exporter:
        checks["pdf"] = verify_pdf(exporter.export(target), slides)
    logger.info("Built deck.", extra={"extra_data": {"path": str(target), "slides": len(slides)}})
    return {"status": "passed", "path": target.name, "slide_count": len(slides), "checks": checks}
