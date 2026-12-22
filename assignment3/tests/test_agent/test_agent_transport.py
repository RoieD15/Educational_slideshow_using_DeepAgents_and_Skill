import json

import httpx
import pytest
from langchain_openai import ChatOpenAI

from deck_generator.agent import build_brief_prompt, create_deck_agent
from deck_generator.agent.middleware import ALLOWED_TOOLS
from deck_generator.const import SKILL_VIRTUAL_PATH
from deck_generator.spec import load_snippets


def _reply(requests: list, request: httpx.Request) -> httpx.Response:
    requests.append(json.loads(request.content))
    message = {"role": "assistant", "content": "Finished"}
    if len(requests) == 1:
        message = {"role": "assistant", "content": None, "tool_calls": [{
            "id": "read_1", "type": "function",
            "function": {"name": "read_file", "arguments": json.dumps({"file_path": SKILL_VIRTUAL_PATH})}}]}
    return httpx.Response(200, json={
        "id": "test", "object": "chat.completion", "created": 1, "model": "fake",
        "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls" if len(requests) == 1 else "stop"}],
    })


@pytest.fixture
def fake_run(session, brief, sources):
    """Model reads the skill, then claims it is finished without building anything."""
    requests: list = []
    with httpx.Client(transport=httpx.MockTransport(lambda r: _reply(requests, r))) as client:
        model = ChatOpenAI(model="fake", api_key="offline-test", http_client=client, max_retries=0,
                           base_url="https://example.invalid/v1")
        agent = create_deck_agent(model, session)
        agent.invoke({"messages": [{"role": "user", "content": build_brief_prompt(brief, sources, load_snippets())}]},
                     {"recursion_limit": 12})
    return session, requests


def test_skill_read_is_recorded(fake_run):
    session, _ = fake_run
    assert session.skill_read is True


def test_only_allowed_tools_offered(fake_run):
    _, requests = fake_run
    assert {tool["function"]["name"] for tool in requests[0]["tools"]} == ALLOWED_TOOLS


def test_model_calls_counted(fake_run):
    session, _ = fake_run
    assert session.model_calls == 2


def test_claimed_success_without_build_fails(fake_run):
    session, _ = fake_run
    assert session.finish()["status"] == "failed"


def test_model_sees_why_a_slide_was_rejected(session, outline):
    slide = {key: outline["slides"][1][key] for key in ("id", "title", "level", "kind", "content", "notes", "sources")}
    slide["content"] = [["א" * 30, "ב"], ["ג", "ד"], ["ה", "ו"]]
    call = {"id": "write_1", "type": "function",
            "function": {"name": "write_outline", "arguments": json.dumps({"slides": [slide]})}}
    replies = iter([{"role": "assistant", "content": None, "tool_calls": [call]},
                    {"role": "assistant", "content": "Finished"}])
    session.skill_read = True

    def respond(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": "test", "object": "chat.completion", "created": 1, "model": "fake",
                                         "choices": [{"index": 0, "message": next(replies), "finish_reason": "stop"}]})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        model = ChatOpenAI(model="fake", api_key="offline-test", http_client=client, max_retries=0,
                           base_url="https://example.invalid/v1")
        result = create_deck_agent(model, session).invoke({"messages": [{"role": "user", "content": "go"}]},
                                                          {"recursion_limit": 12})
    feedback = next(message.content for message in result["messages"] if message.type == "tool")
    assert "row 1 column 1 has 30 characters, limit 22" in feedback
