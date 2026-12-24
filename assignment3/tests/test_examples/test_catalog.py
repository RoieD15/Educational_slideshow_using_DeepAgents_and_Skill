import pytest
from langchain_core.language_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from deck_generator.examples import catalog


@pytest.mark.parametrize(("code", "expected"), [("AI101", "Python"), ("db201", "SQL"), ("ZZ999", "Unknown course")])
def test_course_lookup(code, expected):
    assert catalog.course_lookup.invoke({"code": code}) == expected


@pytest.mark.parametrize(("code", "answer"), [("AI101", "Python"), ("DB201", "SQL"), ("ZZ999", "Check the course code")])
def test_graph_answer(code, answer):
    assert catalog.graph(code) == answer


class _ScriptedModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def _lookup_call() -> AIMessage:
    return AIMessage("", tool_calls=[{"name": "course_lookup", "args": {"code": "AI101"}, "id": "call_1"}])


def test_manual_returns_answer_text():
    model = _ScriptedModel(messages=iter([_lookup_call(), AIMessage("Python")]))
    assert catalog.manual(model) == "Python"


def test_chat_returns_follow_up_text():
    model = _ScriptedModel(messages=iter([_lookup_call(), AIMessage("Python"), AIMessage("AI101")]))
    assert catalog.chat(model) == "AI101"
