from __future__ import annotations

import re
from collections.abc import Iterator

from pydantic import ValidationError

from deck_generator.const import MAX_SLIDE_COUNT, MIN_SLIDE_COUNT
from deck_generator.core import ensure
from deck_generator.spec.inputs import Brief, Source
from deck_generator.spec.models import LEVEL_APIS, LEVEL_CONCEPTS, LEVEL_KINDS, RESULT_LABELS, SNIPPET_LEVELS, Slide

REQUIRED_SECTIONS = {"goals", "diagram", "comparison", "choice", "skill", "process", "checks", "summary"}


def validate_outline(data: dict, brief: Brief, sources: dict[str, Source]) -> list[Slide]:
    """Validate the whole outline and report every problem at once, so one repair can fix them all."""
    ensure(brief.language == "he" and set(brief.allowed_sources) <= sources.keys(), "Brief mismatch")
    raw_slides = data["slides"]
    ensure(MIN_SLIDE_COUNT <= len(raw_slides) <= MAX_SLIDE_COUNT and len(raw_slides) == brief.slide_count,
           f"Slide count vs brief: have {len(raw_slides)}, need {brief.slide_count}")
    slides, problems = _parse_slides(raw_slides, brief)
    if not problems:
        problems = [*_duplicate_problems(slides), *_level_problems(slides), *_section_problems(slides)]
    ensure(not problems, " | ".join(problems))
    return slides


def _parse_slides(raw_slides: list[dict], brief: Brief) -> tuple[list[Slide], list[str]]:
    slides, problems = [], []
    for number, raw in enumerate(raw_slides, 1):
        try:
            slide = Slide.model_validate(raw)
        except ValidationError as e:
            problems.append(f"Slide {number}: {e.errors(include_input=False)[0]['msg']}")
            continue
        slides.append(slide)
        unknown = sorted(set(slide.sources) - set(brief.allowed_sources))
        if unknown:
            problems.append(f"Unknown source on {slide.id}: {unknown}")
    return slides, problems


def _duplicate_problems(slides: list[Slide]) -> Iterator[str]:
    for field in ("id", "title"):
        values = [getattr(slide, field) for slide in slides]
        repeated = sorted({value for value in values if values.count(value) > 1})
        if repeated:
            yield f"Duplicate {field}: {repeated}"


def _section_problems(slides: list[Slide]) -> Iterator[str]:
    kinds = [slide.kind for slide in slides]
    if kinds[0] != "cover" or kinds[-1] != "sources":
        yield "Check cover and sources: the first slide must be the cover, the last must be sources"
    missing_sections = sorted(REQUIRED_SECTIONS - set(kinds))
    if missing_sections:
        yield f"Missing required section: {missing_sections}"
    unused_snippets = sorted(set(SNIPPET_LEVELS) - {slide.snippet for slide in slides})
    if unused_snippets:
        yield f"Missing reviewed example: add a code slide for {unused_snippets}"
    for slide in slides:
        if slide.kind == "comparison":
            cells = {cell for row in slide.content for cell in row}
            missing_apis = [api for api in LEVEL_APIS.values() if api not in cells]
            if missing_apis:
                yield (f"Comparison coverage on {slide.id}: these API names need a cell containing only the name: "
                       f"{missing_apis}")


def _level_problems(slides: list[Slide]) -> Iterator[str]:
    for level, api in LEVEL_APIS.items():
        group = [slide for slide in slides if slide.level == level]
        missing_kinds = sorted(LEVEL_KINDS - {slide.kind for slide in group})
        if missing_kinds:
            yield f"Missing content for level {level}: {missing_kinds}"
        mechanisms = [slide for slide in group if slide.kind == "mechanism"]
        if mechanisms and not any(api in str(slide.content) for slide in mechanisms):
            yield f"Missing API {level}: the content of {mechanisms[0].id} must name {api}"
        if mechanisms:
            text = " ".join(cell for slide in mechanisms for row in slide.content for cell in row)
            missing_concepts = [name for name, pattern in LEVEL_CONCEPTS[level] if not re.search(pattern, text)]
            if missing_concepts:
                yield f"Missing explanation on {mechanisms[0].id}, add to its content: {missing_concepts}"
            if level > 1 and any(row[0] == "ChatOpenAI" for slide in mechanisms for row in slide.content):
                yield (f"ChatOpenAI belongs to level 1: on {mechanisms[0].id} use that row to explain "
                       f"how {api} works")
        for slide in group:
            if slide.kind == "result" and [row[0] for row in slide.content] != RESULT_LABELS:
                yield f"Result labels on {slide.id} must be {RESULT_LABELS}"
