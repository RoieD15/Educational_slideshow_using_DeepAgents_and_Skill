import pytest
from pydantic import ValidationError

from deck_generator.spec import Slide, lecture_order, load_snippets, normalize_slide


def _slide(outline: dict, slide_id: str) -> dict:
    return next(s for s in outline["slides"] if s["id"] == slide_id)


def _code_slide(outline: dict) -> dict:
    return next(s for s in outline["slides"] if s["kind"] == "code")


def test_valid_slide_parses(outline):
    assert Slide.model_validate(outline["slides"][1]).id == "goals"


@pytest.mark.parametrize(("field", "value", "message"), [
    ("title", "שקופית TODO", "Unfinished"),
    ("title", "כותרת עם נקודה.", "final period"),
    ("title", "English title", "Hebrew title"),
    ("notes", "קצר מדי", "notes must contain"),
    ("title", "מערכת המיומנויות (Skills", "Unbalanced brackets"),
    ("content", [["תווית", "מזהה مهارات"], ["ג", "ד"], ["ה", "ו"]], "Only Hebrew and Latin"),
    ("content", [["תווית", "נשמר בקובץ /guide.md"], ["ג", "ד"], ["ה", "ו"]], "without a leading"),
    ("content", [["תווית", "העיטור @tool מגדיר כלי"], ["ג", "ד"], ["ה", "ו"]], "without a leading"),
    ("sources", ["L1", "L1"], "Repeated source"),
    ("level", 2, "Incorrect level"),
    ("code", "print('x')", "Unexpected code fields"),
    ("content", [["רק שורה", "אחת"]], "content matrix"),
    ("content", [["א" * 23, "ב"], ["ג", "ד"], ["ה", "ו"]], "Layout budget"),
    ("content", [["", "ב"], ["ג", "ד"], ["ה", "ו"]], "Empty or multiline"),
])
def test_invalid_field_rejected(outline, field, value, message):
    data = dict(outline["slides"][1], **{field: value})
    with pytest.raises(ValidationError, match=message):
        Slide.model_validate(data)


@pytest.mark.parametrize(("field", "value", "message"), [
    ("code", "if (", "Invalid Python syntax"),
    ("code", "x = 1", "reviewed snippet"),
    ("snippet", "graph", "Wrong example"),
    ("mode", "illustration", "Execution label"),
    ("depends_on", "", "depends on"),
    ("input", "", "Input and expected"),
    ("input", "agent.invoke(AI101)", "not a line of code"),
    ("content", [["Course lookup"]], "Hebrew sentence"),
])
def test_invalid_code_slide_rejected(outline, field, value, message):
    data = dict(_code_slide(outline), **{field: value})
    if field == "snippet":
        data["code"] = load_snippets()["graph"]
    with pytest.raises(ValidationError, match=message):
        Slide.model_validate(data)


def test_normalize_fills_code_from_catalog(outline):
    data = {k: v for k, v in _slide(outline, "lookup").items() if k not in ("code", "mode", "depends_on")}
    assert normalize_slide(data)["code"] == load_snippets()["direct"]


def test_normalize_sets_illustration_mode(outline):
    data = {k: v for k, v in _slide(outline, "manual").items() if k not in ("code", "mode", "depends_on")}
    assert normalize_slide(data)["mode"] == "illustration"


def test_long_cover_title_rejected(outline):
    data = dict(outline["slides"][0], title="ארבע רמות של פיתוח סוכנים בקטלוג הקורסים")
    with pytest.raises(ValidationError, match="Cover title has 40 characters"):
        Slide.model_validate(data)


def test_lecture_order_restores_shuffled_outline(outline):
    ordered = lecture_order(outline["slides"][::-1])
    assert [(s["level"], s["kind"]) for s in ordered] == [(s["level"], s["kind"]) for s in outline["slides"]]


def test_cover_title_names_the_topic(outline):
    with pytest.raises(ValidationError, match="must name the topic"):
        Slide.model_validate(dict(outline["slides"][0], title="שער המצגת"))
