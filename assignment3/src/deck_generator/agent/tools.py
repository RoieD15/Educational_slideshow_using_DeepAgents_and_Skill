from __future__ import annotations

from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, Field

from deck_generator.agent.session import GenerationSession
from deck_generator.spec.models import SlideKind


_CONTENT_HELP = """List of rows, each row a list of cells, e.g. [["label", "text"], ["label", "text"], ["label", "text"]].
cover and code: 1 row of 1 cell, [["text"]].
diagram: 4 rows of 2 (15 and 23 characters).
comparison: 5 rows of 4 (24 each), a header row and then one row per level: level, API name, what it saves, our job.
Other kinds: 3 rows of 2 (22 and 83)."""


class SlideDraft(BaseModel):
    """One slide as the model writes it; the session validates it against the full schema."""
    id: str = Field(description="Unique lowercase English id, e.g. 'goals'")
    title: str = Field(description="Hebrew title, at most 53 characters (32 on the cover), no final period")
    level: int = Field(description="0 for general slides, 1-4 for the abstraction level")
    kind: SlideKind
    content: list[list[str]] = Field(description=_CONTENT_HELP)
    notes: str = Field(description="Hebrew speaker notes, 20-60 words")
    sources: list[str] = Field(description="One to six source ids from the brief that support this slide")
    snippet: str = Field(default="", description="Code slides only: direct, manual, graph, chat or guide")
    input: str = Field(default="", description="Code slides only: exactly AI101 for direct and graph; otherwise "
                                                "the question, containing AI101, up to 58 characters, not a line of code")
    expected: str = Field(default="", description="Code slides only: exactly Python for direct and graph; otherwise "
                                                  "up to 72 characters with Python (manual), AI101 (chat), "
                                                  "or both Python and guide.md (guide)")


def create_tools(session: GenerationSession) -> list[BaseTool]:

    @tool
    def write_outline(slides: list[SlideDraft], reason: str = "") -> dict:
        """Append or replace up to six slide objects by id. Explain a repair in reason."""
        return session.write_outline([slide.model_dump() if isinstance(slide, BaseModel) else slide
                                      for slide in slides], reason)

    @tool
    def check_outline() -> dict:
        """Check the entire outline before each build."""
        return session.check_outline()

    @tool
    def build_deck(spec_path: str, output_name: str) -> dict:
        """Build the validated outline.json as deck.pptx, export and verify both files."""
        return session.build_deck(spec_path, output_name)

    return [write_outline, check_outline, build_deck]
