import copy
import shutil
from pathlib import Path

import pytest

from deck_generator.core import read_json
from deck_generator.deck import PdfExporter, build_deck, find_soffice
from deck_generator.spec import load_brief, load_sources, validate_outline

FIXTURES = Path(__file__).parent / "fixtures"
_VALID_OUTLINE = read_json(FIXTURES / "valid_outline.json")


def _build(folder: Path, with_pdf: bool) -> Path:
    shutil.copyfile(FIXTURES / "valid_outline.json", folder / "outline.json")
    exporter = PdfExporter() if with_pdf else None
    build_deck("outline.json", "deck.pptx", root=folder, brief=load_brief(), sources=load_sources(), exporter=exporter)
    return folder


@pytest.fixture
def outline() -> dict:
    return copy.deepcopy(_VALID_OUTLINE)


@pytest.fixture(scope="session")
def brief():
    return load_brief()


@pytest.fixture(scope="session")
def sources():
    return load_sources()


@pytest.fixture(scope="session")
def slides():
    return validate_outline(copy.deepcopy(_VALID_OUTLINE), load_brief(), load_sources())


@pytest.fixture(scope="session")
def built_deck(tmp_path_factory) -> Path:
    return _build(tmp_path_factory.mktemp("deck"), with_pdf=False)


@pytest.fixture(scope="session")
def built_deck_with_pdf(tmp_path_factory) -> Path:
    if not find_soffice():
        pytest.skip("LibreOffice is not installed")
    return _build(tmp_path_factory.mktemp("deck_pdf"), with_pdf=True)
