"""A single contract for the agent, the builder and the offline verifier."""
import ast
import json
import re
from datetime import date
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "workspace"
SKILL = "/skills/four-levels-he-deck/SKILL.md"
HE = re.compile("[א-ת]")
BAD = re.compile(r"\b(?:TODO|TBD|FIXME|placeholder|lorem ipsum)\b|\{\{|<[^>]*>|להשלים כאן|ממלא מקום|sk-[a-zA-Z0-9_-]{15,}", re.I)
LEVELS = ["", "אבני בניין", "תזמור", "סוכן", "מסגרת עבודה לסוכן"]
API = ["", "ChatOpenAI", "StateGraph", "create_agent", "create_deep_agent"]
SNIP = {"direct": 1, "manual": 1, "graph": 2, "chat": 3, "guide": 4}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inside(root, relative):
    """Reject absolute, cross-platform, traversal and symlink escape paths."""
    from pathlib import PureWindowsPath
    require(isinstance(relative, str) and relative and "\\" not in relative
            and not PureWindowsPath(relative).drive and not Path(relative).is_absolute()
            and ".." not in Path(relative).parts, "Relative path required")
    root = root.resolve()
    path = (root / relative).resolve()
    require(path != root and path.is_relative_to(root), "Outside workspace")
    return path


def names(root, spec_path, output_name):
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,60}\.pptx", output_name), "Unsafe output name")
    spec, output = inside(root, spec_path), inside(root, output_name)
    require(spec.suffix == ".json" and spec.is_file() and spec.stat().st_size < 400_000,
            "Expected a local JSON spec under 400 KB")
    require(not output.exists(), "Refusing to overwrite an existing deck")
    return spec, output


def sources():
    items = read(ROOT / "sources.json")
    index = {s["id"]: s for s in items}
    require(len(items) == len(index), "Duplicate source")
    for s in items:
        require(all(s.get(k, "").strip() for k in ("id", "title", "url", "type", "checked", "fact")), "Empty source field")
        date.fromisoformat(s["checked"])
        url = urlparse(s["url"])
        require((url.scheme == "https" and url.netloc) or (url.scheme == "file" and s["id"] == "CLASS"), "Source URL")
    return index


class Slide(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,26}$")
    title: str = Field(min_length=4, max_length=53)
    level: int = Field(ge=0, le=4)
    kind: Literal["cover", "goals", "diagram", "mechanism", "code", "result",
                  "comparison", "choice", "skill", "process", "checks", "summary", "sources", "example"]
    content: list[list[str]]
    notes: str
    sources: list[str] = Field(min_length=1, max_length=6)
    snippet: str = ""
    code: str = ""
    input: str = ""
    expected: str = ""
    mode: Literal["", "local", "illustration"] = ""

    @model_validator(mode="after")
    def check(self):
        require(bool(HE.search(self.title)) and not self.title.endswith("."), "Use a Hebrew title without a final period")
        require(20 <= len(self.notes.split()) <= 60 and len(HE.findall(self.notes)) >= 40, "Hebrew notes must contain 20–60 words")
        require(not BAD.search(self.model_dump_json()), "Unfinished or sensitive content")
        require(bool(self.level) == (self.kind in {"mechanism", "code", "result"}), "Incorrect level")
        require(all(cell.strip() and "\n" not in cell for row in self.content for cell in row), "Empty or multiline cell")
        if self.kind == "code":
            require(SNIP.get(self.snippet) == self.level, "Wrong example for level")
            require(self.mode == ("local" if self.snippet in ("direct", "graph") else "illustration"), "Execution label")
            require(self.input and self.expected and len(self.input) <= 58 and len(self.expected) <= 72, "Input and expected output required")
            try:
                ast.parse(self.code)
            except SyntaxError as exc:
                raise ValueError("Invalid Python syntax") from exc
            require(self.code == read(ROOT / "snippets.json")[self.snippet], "Use reviewed snippet")
            require("AI101" in self.code and "AI101" in self.input, "Input mismatch")
            require(("AI101" if self.snippet == "chat" else "Python") in self.expected, "Expected fact missing")
            shape = (1, 1)
        else:
            require(not any((self.snippet, self.code, self.input, self.expected, self.mode)), "Unexpected code fields")
            shape = {"cover": (1, 1), "diagram": (4, 2), "comparison": (5, 4)}.get(self.kind, (3, 2))
        require(len(self.content) == shape[0] and all(len(r) == shape[1] for r in self.content), f"Expected {shape} content matrix")
        for row in self.content:
            limits = {"diagram": [15, 23], "comparison": [24]*4, "cover": [66], "code": [75]}.get(self.kind, [22, 83])
            require(all(len(v) <= n for v, n in zip(row, limits)), f"Layout budget exceeded {limits}")
        return self


def normalize(item):
    """Expand only a named example. Never interpret model text as executable code."""
    data = dict(item)
    key = data.get("snippet")
    if key in SNIP:
        data.setdefault("code", read(ROOT / "snippets.json")[key])
        data.setdefault("mode", "local" if key in ("direct", "graph") else "illustration")
    return Slide.model_validate(data).model_dump()


def validate(data):
    brief = read(ROOT / "brief.json")
    known = sources()
    require(brief["language"] == "he" and set(brief["allowed_sources"]) <= known.keys(), "Brief mismatch")
    slides = data["slides"]
    require(20 <= len(slides) <= 24 and len(slides) == brief["slide_count"], "Slide count vs brief")
    items = []
    for i, s in enumerate(slides, 1):
        try:
            item = Slide.model_validate(s)
        except ValidationError as exc:
            raise ValueError(f"Slide {i}: {exc.errors(include_input=False)[0]['msg']}") from exc
        require(set(item.sources) <= set(brief["allowed_sources"]), f"Unknown source on {item.id}")
        items.append(item)
    for field in ("id", "title"):
        require(len({getattr(s, field) for s in items}) == len(items), f"Duplicate {field}")
    kinds = [s.kind for s in items]
    require(kinds[0] == "cover" and kinds[-1] == "sources", "Check cover and sources")
    require(set("goals diagram comparison choice skill process checks summary".split()) <= set(kinds), "Missing required section")
    for level in range(1, 5):
        group = [s for s in items if s.level == level]
        require({"mechanism", "code", "result"} <= {s.kind for s in group}, f"Missing content for level {level}")
        require(any(API[level] in str(s.content) for s in group if s.kind == "mechanism"), f"Missing API {level}")
        require(all([r[0] for r in s.content] == ["תוצאה", "מגבלה", "מתי לבחור"] for s in group if s.kind == "result"), "Result labels")
    require(set(SNIP) <= {s.snippet for s in items}, "Missing reviewed example")
    require(all(any(api in row for row in items[kinds.index("comparison")].content) for api in API[1:]), "Comparison coverage")
    return items
