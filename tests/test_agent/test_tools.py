from unittest.mock import MagicMock

from deck_generator.agent.tools import create_tools


def _write_outline(session):
    return create_tools(session)[0]


def _goals_draft(outline: dict) -> dict:
    slide = outline["slides"][1]
    return {k: slide[k] for k in ("id", "title", "level", "kind", "content", "notes", "sources")}


def test_write_outline_passes_plain_dicts():
    session = MagicMock()
    _write_outline(session).invoke({"slides": [{"id": "x", "title": "כותרת", "level": 0, "kind": "goals",
                                                "content": [["a", "b"]], "notes": "n", "sources": ["L1"]}]})
    assert isinstance(session.write_outline.call_args.args[0][0], dict)


def test_write_outline_saves_through_session(ready_session, outline):
    ready_session.outline_path.unlink()
    result = _write_outline(ready_session).invoke({"slides": [_goals_draft(outline)]})
    assert result["count"] == 1


def test_draft_schema_lists_slide_kinds():
    schema = _write_outline(MagicMock()).args_schema.model_json_schema()
    assert "comparison" in schema["$defs"]["SlideDraft"]["properties"]["kind"]["enum"]
