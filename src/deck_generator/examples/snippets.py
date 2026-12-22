from __future__ import annotations

import inspect
from collections.abc import Callable
from textwrap import dedent

from deck_generator.core import SpecError, ensure
from deck_generator.examples import catalog
from deck_generator.spec import load_snippets


def _body(function: Callable) -> str:
    # drop the def line and show the returned value as a named result
    return dedent(inspect.getsource(function).split("\n", 1)[1]).strip().replace("\nreturn ", "\nresult = ")


def render_snippets() -> dict[str, str]:
    """Project the reviewed catalog functions into short, syntactically complete slide excerpts."""
    return {
        "direct": inspect.getsource(catalog.course_lookup.func).strip() + "\n\n" + _body(catalog.direct),
        "manual": _body(catalog.manual),
        "graph": _body(catalog.graph).replace('{"code": code}', '{"code": "AI101"}'),
        "chat": _body(catalog.chat),
        "guide": _body(catalog.guide),
    }


def check_snippets_match_catalog() -> None:
    ensure(render_snippets() == load_snippets(), "Example drift between catalog and snippets.json", SpecError)


def run_local_examples() -> dict:
    """Run the examples that need no model and check them against the catalog."""
    results = {"direct": catalog.direct(), "graph": [catalog.graph(code) for code in ("AI101", "DB201", "ZZ999")]}
    expected = {"direct": "Python", "graph": [
        {"code": "AI101", "fact": "Python", "answer": "Python"},
        {"code": "DB201", "fact": "SQL", "answer": "SQL"},
        {"code": "ZZ999", "fact": "Unknown course", "answer": "Check the course code"},
    ]}
    ensure(results == expected, "Local examples returned unexpected results", SpecError)
    return results
