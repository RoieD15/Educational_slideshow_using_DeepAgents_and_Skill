import pytest

from deck_generator.examples import catalog


@pytest.mark.parametrize(("code", "expected"), [("AI101", "Python"), ("db201", "SQL"), ("ZZ999", "Unknown course")])
def test_course_lookup(code, expected):
    assert catalog.course_lookup.invoke({"code": code}) == expected


@pytest.mark.parametrize(("code", "answer"), [("AI101", "Python"), ("DB201", "SQL"), ("ZZ999", "Check the course code")])
def test_graph_answer(code, answer):
    assert catalog.graph(code)["answer"] == answer
