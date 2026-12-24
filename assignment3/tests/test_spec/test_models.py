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
    ("content", [["תווית", "ניהול נתיבים בצורה מבודדת ובטוחה"], ["ג", "ד"], ["ה", "ו"]], "not isolated or secure"),
    ("content", [["תווית", "שמירה לפי תעודת זהות"], ["ג", "ד"], ["ה", "ו"]], "write thread_id"),
    ("title", "מנגנון הSkill במערכת", "Hebrew prefix"),
    ("title", "שימוש ב StateGraph בקורס", "Hebrew prefix"),
    ("title", "בדיקת גבולות, גופים וכיוון", "גופנים"),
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
    ("input", "מה דרישת הקדם של AI101?", "exactly AI101"),
    ("expected", "הפלט הוא Python", "exactly Python"),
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


def test_model_example_needs_a_full_question(outline):
    with pytest.raises(ValidationError, match="full question"):
        Slide.model_validate(dict(_slide(outline, "manual"), input="AI101"))


def test_missing_course_is_not_an_error(outline):
    data = dict(outline["slides"][1], content=[["תוצאה", "הקוד ZZ999 מחזיר שגיאת קורס"], ["ג", "ד"], ["ה", "ו"]])
    with pytest.raises(ValidationError, match="request to check the course code"):
        Slide.model_validate(data)


def test_level_1_uses_the_call_id(outline):
    with pytest.raises(ValidationError, match="tool_call_id"):
        Slide.model_validate(dict(_slide(outline, "request"), title="התוצאה חוזרת עם מזהה השיחה"))


def test_saying_there_is_no_error_is_allowed(outline):
    data = dict(outline["slides"][1], content=[["תוצאה", "הקוד ZZ999 מקבל בקשה לבדיקה ולא שגיאה"], ["ג", "ד"], ["ה", "ו"]])
    assert Slide.model_validate(data).id == "goals"


def test_guide_output_names_the_file(outline):
    with pytest.raises(ValidationError, match="guide.md"):
        Slide.model_validate(dict(_slide(outline, "guide"), expected="Python"))


def test_isolating_a_check_is_not_a_security_claim(outline):
    data = dict(outline["slides"][1], content=[["תווית", "הבדיקה מבודדת את הכלי"], ["ג", "ד"], ["ה", "ו"]])
    assert Slide.model_validate(data).id == "goals"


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
