import pytest

from deck_generator.core import SpecError
from deck_generator.spec import validate_outline


def _drop_level(outline: dict, level: int) -> dict:
    for slide in outline["slides"]:
        if slide["level"] == level:
            slide.update(level=2, kind="mechanism", content=[["StateGraph", "רשומה"]] * 3,
                         code="", depends_on="", snippet="", mode="", input="", expected="")
    return outline


def test_valid_outline_has_23_slides(outline, brief, sources):
    assert len(validate_outline(outline, brief, sources)) == 23


def test_missing_level_rejected(outline, brief, sources):
    with pytest.raises(SpecError, match="Missing content for level 3"):
        validate_outline(_drop_level(outline, 3), brief, sources)


def test_wrong_slide_count_rejected(outline, brief, sources):
    outline["slides"].pop(2)
    with pytest.raises(SpecError, match="Slide count"):
        validate_outline(outline, brief, sources)


@pytest.mark.parametrize(("field", "value", "message"), [
    ("id", "start", "Duplicate id"),
    ("sources", ["BAD"], "Unknown source"),
    ("notes", "קצר מדי", "20"),
])
def test_bad_second_slide_rejected(outline, brief, sources, field, value, message):
    outline["slides"][1][field] = value
    with pytest.raises(SpecError, match=message):
        validate_outline(outline, brief, sources)


def test_cover_must_come_first(outline, brief, sources):
    outline["slides"][0], outline["slides"][1] = outline["slides"][1], outline["slides"][0]
    with pytest.raises(SpecError, match="cover and sources"):
        validate_outline(outline, brief, sources)


def test_comparison_must_name_every_api(outline, brief, sources):
    table = next(s for s in outline["slides"] if s["kind"] == "comparison")
    table["content"] = [[cell.replace("StateGraph", "Graph") for cell in row] for row in table["content"]]
    with pytest.raises(SpecError, match="Comparison coverage"):
        validate_outline(outline, brief, sources)


def test_all_problems_reported_together(outline, brief, sources):
    for slide in outline["slides"]:
        if slide["kind"] == "mechanism":
            slide["content"] = [["תווית", "הסבר"]] * 3
    with pytest.raises(SpecError, match="Missing API 1.*Missing API 2.*Missing API 3.*Missing API 4"):
        validate_outline(outline, brief, sources)
