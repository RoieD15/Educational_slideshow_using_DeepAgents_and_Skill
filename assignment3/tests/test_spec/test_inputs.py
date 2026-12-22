import json

import pytest
from pydantic import ValidationError

from deck_generator.core import SpecError
from deck_generator.spec import load_sources


def _write(tmp_path, items):
    path = tmp_path / "sources.json"
    path.write_text(json.dumps(items), encoding="utf-8")
    return path


def _source(**overrides):
    return {"id": "L1", "title": "t", "url": "https://x.org/a", "type": "doc", "checked": "2026-12-21",
            "fact": "f", **overrides}


def test_sources_load_by_id(tmp_path):
    assert list(load_sources(_write(tmp_path, [_source()]))) == ["L1"]


def test_duplicate_source_rejected(tmp_path):
    with pytest.raises(SpecError, match="Duplicate source"):
        load_sources(_write(tmp_path, [_source(), _source()]))


@pytest.mark.parametrize("overrides", [{"url": "http://x.org"}, {"url": "file:///x.pdf"}, {"title": " "},
                                       {"checked": "yesterday"}])
def test_bad_source_rejected(tmp_path, overrides):
    with pytest.raises(ValidationError):
        load_sources(_write(tmp_path, [_source(**overrides)]))


def test_local_lecture_may_use_file_url(tmp_path):
    assert load_sources(_write(tmp_path, [_source(id="CLASS", url="file:///lecture.pdf")]))["CLASS"].id == "CLASS"
