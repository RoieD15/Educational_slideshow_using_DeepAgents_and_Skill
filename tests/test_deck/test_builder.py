import shutil
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from pptx import Presentation

from deck_generator.core import PathError, SpecError
from deck_generator.deck import build_deck

FIXTURES = Path(__file__).parents[1] / "fixtures"


def test_deck_has_one_slide_per_outline_entry(built_deck):
    assert len(Presentation(str(built_deck / "deck.pptx")).slides) == 23


def test_build_refuses_existing_output(built_deck, brief, sources):
    with pytest.raises(PathError, match="overwrite"):
        build_deck("outline.json", "deck.pptx", root=built_deck, brief=brief, sources=sources)


def test_build_rejects_invalid_spec(tmp_path, brief, sources):
    (tmp_path / "outline.json").write_text('{"slides": []}', encoding="utf-8")
    with pytest.raises(SpecError, match="Slide count"):
        build_deck("outline.json", "deck.pptx", root=tmp_path, brief=brief, sources=sources)


def test_build_calls_exporter_once(tmp_path, brief, sources):
    shutil.copyfile(FIXTURES / "valid_outline.json", tmp_path / "outline.json")
    exporter = MagicMock()
    exporter.export.side_effect = RuntimeError("stop after export call")
    with pytest.raises(RuntimeError):
        build_deck("outline.json", "deck.pptx", root=tmp_path, brief=brief, sources=sources, exporter=exporter)
    assert exporter.export.call_count == 1
