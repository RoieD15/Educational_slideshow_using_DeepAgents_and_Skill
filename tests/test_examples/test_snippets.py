from unittest.mock import patch

import pytest

from deck_generator.core import SpecError
from deck_generator.examples import check_snippets_match_catalog, render_snippets, run_local_examples


def test_snippets_file_matches_catalog():
    assert check_snippets_match_catalog() is None


def test_drift_detected():
    with patch("deck_generator.examples.snippets.load_snippets", return_value={"direct": "x"}):
        with pytest.raises(SpecError, match="drift"):
            check_snippets_match_catalog()


def test_rendered_snippets_show_result_line():
    assert render_snippets()["graph"].endswith('result = g.compile().invoke({"code": "AI101"})')


def test_local_examples_direct():
    assert run_local_examples()["direct"] == "Python"
