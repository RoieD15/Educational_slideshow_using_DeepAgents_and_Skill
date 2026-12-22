from __future__ import annotations

import ast
import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from deck_generator.const import NOTES_MAX_WORDS, NOTES_MIN_WORDS
from deck_generator.core import ensure
from deck_generator.spec.inputs import load_snippets

HEBREW_LETTER = re.compile("[א-ת]")
FORBIDDEN_TEXT = re.compile(
    r"\b(?:TODO|TBD|FIXME|placeholder|lorem ipsum)\b|\{\{|<[^>]*>|להשלים כאן|ממלא מקום|sk-[a-zA-Z0-9_-]{15,}",
    re.IGNORECASE,
)
# a leading / or @ jumps to the other side of the word in right-to-left text
_LEADING_SYMBOL = re.compile(r"(?<![\w/.])[/@]\w")
_CODE_IN_INPUT = re.compile(r"=|\w\(")
_BRACKETS = ("()", "[]", "{}")

LEVEL_NAMES = {1: "אבני בניין", 2: "תזמור", 3: "סוכן", 4: "מסגרת עבודה לסוכן"}
LEVEL_APIS = {1: "ChatOpenAI", 2: "StateGraph", 3: "create_agent", 4: "create_deep_agent"}
SNIPPET_LEVELS = {"direct": 1, "manual": 1, "graph": 2, "chat": 3, "guide": 4}
LOCAL_SNIPPETS = {"direct", "graph"}
SNIPPET_DEPENDENCIES = {
    "direct": "catalog",
    "manual": "course_lookup, llm",
    "graph": "course_lookup, State, lookup, route, hit, miss",
    "chat": "course_lookup, llm",
    "guide": "course_lookup, llm, folder",
}
LEVEL_KINDS = {"mechanism", "code", "result"}
RESULT_LABELS = ["תוצאה", "מגבלה", "מתי לבחור"]

SlideKind = Literal["cover", "goals", "diagram", "mechanism", "code", "result", "comparison",
                    "choice", "skill", "process", "checks", "summary", "sources", "example"]

# content matrix shape (rows, columns) and per-column character budgets
_DEFAULT_SHAPE = (3, 2)
_SHAPES = {"cover": (1, 1), "diagram": (4, 2), "comparison": (5, 4), "code": (1, 1)}
_DEFAULT_LIMITS = [22, 83]
_LIMITS = {"diagram": [15, 23], "comparison": [24] * 4, "cover": [66], "code": [75]}
_MAX_COVER_TITLE_CHARS = 32
_MAX_INPUT_CHARS = 58
_MAX_EXPECTED_CHARS = 72
_MIN_NOTES_HEBREW_LETTERS = 40


class Slide(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,26}$")
    title: str = Field(min_length=4, max_length=53)
    level: int = Field(ge=0, le=4)
    kind: SlideKind
    content: list[list[str]]
    notes: str
    sources: list[str] = Field(min_length=1, max_length=6)
    snippet: str = ""
    code: str = ""
    depends_on: str = ""
    input: str = ""
    expected: str = ""
    mode: Literal["", "local", "illustration"] = ""

    @model_validator(mode="after")
    def _check(self) -> "Slide":
        ensure(HEBREW_LETTER.search(self.title) and not self.title.endswith("."),
               "Use a Hebrew title without a final period")
        ensure(NOTES_MIN_WORDS <= len(self.notes.split()) <= NOTES_MAX_WORDS
               and len(HEBREW_LETTER.findall(self.notes)) >= _MIN_NOTES_HEBREW_LETTERS,
               f"Hebrew notes must contain {NOTES_MIN_WORDS}–{NOTES_MAX_WORDS} words, got {len(self.notes.split())}")
        ensure(not FORBIDDEN_TEXT.search(self.model_dump_json()), "Unfinished or sensitive content")
        ensure(bool(self.level) == (self.kind in LEVEL_KINDS),
               f"Incorrect level: kinds {sorted(LEVEL_KINDS)} use level 1-4, every other kind uses 0")
        ensure(all(cell.strip() and "\n" not in cell for row in self.content for cell in row),
               "Empty or multiline cell")
        ensure(len(set(self.sources)) == len(self.sources), "Repeated source id")
        self._check_prose()
        if self.kind == "code":
            self._check_code()
        else:
            ensure(not any((self.snippet, self.code, self.depends_on, self.input, self.expected, self.mode)), "Unexpected code fields")
        self._check_layout()
        return self

    def _check_prose(self) -> None:
        ensure(self.kind != "cover" or len(self.title) <= _MAX_COVER_TITLE_CHARS,
               f"Cover title has {len(self.title)} characters, limit {_MAX_COVER_TITLE_CHARS}")
        ensure(self.kind != "cover" or "רמות" in self.title, "The cover title must name the topic, the abstraction levels")
        for text in (self.title, self.notes, *(cell for row in self.content for cell in row)):
            foreign = sorted({char for char in text if _is_foreign_letter(char)})
            ensure(not foreign, f"Only Hebrew and Latin letters are allowed, found {foreign} in: {text}")
            ensure(all(text.count(pair[0]) == text.count(pair[1]) for pair in _BRACKETS), f"Unbalanced brackets in: {text}")
            ensure(not (HEBREW_LETTER.search(text) and _LEADING_SYMBOL.search(text)),
                   f"Inside Hebrew text write names without a leading / or @ in: {text}")

    def _check_code(self) -> None:
        allowed = [name for name, level in SNIPPET_LEVELS.items() if level == self.level]
        ensure(self.snippet in allowed, f"Wrong example for level {self.level}: the snippet field is {self.snippet!r}, "
                                        f"it must be exactly one of {allowed}")
        ensure(self.mode == snippet_mode(self.snippet), "Execution label")
        ensure(self.input and self.expected and len(self.input) <= _MAX_INPUT_CHARS
               and len(self.expected) <= _MAX_EXPECTED_CHARS,
               f"Input and expected output required: input has {len(self.input)} characters (1-{_MAX_INPUT_CHARS}), "
               f"expected has {len(self.expected)} (1-{_MAX_EXPECTED_CHARS})")
        ensure(self.depends_on == SNIPPET_DEPENDENCIES[self.snippet], "State the names the code depends on")
        try:
            ast.parse(self.code)
        except SyntaxError as e:
            raise ValueError("Invalid Python syntax") from e
        ensure(self.code == load_snippets()[self.snippet], "Use reviewed snippet")
        ensure("AI101" in self.code and "AI101" in self.input, "Input mismatch: the input text must contain AI101")
        ensure(not _CODE_IN_INPUT.search(self.input),
               "Input is the question or data passed to the code, not a line of code")
        ensure(HEBREW_LETTER.search(self.content[0][0]), "The code slide takeaway must be a Hebrew sentence")
        fact = "AI101" if self.snippet == "chat" else "Python"
        ensure(fact in self.expected, f"Expected fact missing: the expected text must contain {fact}")

    def _check_layout(self) -> None:
        rows, columns = _SHAPES.get(self.kind, _DEFAULT_SHAPE)
        ensure(len(self.content) == rows and all(len(row) == columns for row in self.content),
               f"Expected {(rows, columns)} content matrix (rows, columns)")
        limits = _LIMITS.get(self.kind, _DEFAULT_LIMITS)
        for row_number, row in enumerate(self.content, 1):
            for column_number, (value, limit) in enumerate(zip(row, limits), 1):
                ensure(len(value) <= limit, f"Layout budget exceeded {limits}: row {row_number} column "
                                            f"{column_number} has {len(value)} characters, limit {limit}")


def lecture_order(slides: list[dict]) -> list[dict]:
    """Opening, levels 1-4, then closing; slides of the same kind keep the order they were written in."""
    opening = ["cover", "goals", "diagram", "example"]
    closing = ["comparison", "choice", "skill", "process", "checks", "summary", "sources"]
    within_level = ["mechanism", "code", "result"]

    def position(slide: dict) -> tuple[int, int]:
        kind = slide["kind"]
        if kind in opening:
            return 0, opening.index(kind)
        if kind in closing:
            return len(LEVEL_NAMES) + 1, closing.index(kind)
        return slide["level"], within_level.index(kind)

    return sorted(slides, key=position)


def _is_foreign_letter(char: str) -> bool:
    return char.isalpha() and not unicodedata.name(char, "").startswith(("HEBREW", "LATIN"))


def snippet_mode(snippet: str) -> str:
    return "local" if snippet in LOCAL_SNIPPETS else "illustration"


def normalize_slide(item: dict) -> dict:
    """Fill a code slide from the reviewed snippet catalog; model text is never run as code."""
    data = dict(item)
    snippet = data.get("snippet")
    if snippet in SNIPPET_LEVELS:
        data.setdefault("code", load_snippets()[snippet])
        data.setdefault("depends_on", SNIPPET_DEPENDENCIES[snippet])
        data.setdefault("mode", snippet_mode(snippet))
    return Slide.model_validate(data).model_dump()
