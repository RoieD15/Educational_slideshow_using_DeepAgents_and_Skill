from __future__ import annotations

import json

from langchain.agents.middleware import wrap_model_call, wrap_tool_call
from langchain_core.messages import ToolMessage

from deck_generator.agent.errors import safe_error
from deck_generator.agent.session import GenerationSession
from deck_generator.const import SKILL_VIRTUAL_PATH, WORKSPACE_DIR
from deck_generator.core import DeckError, ensure, resolve_inside, sha256_file

# read_file comes from the Deep Agent filesystem middleware; the rest are our own tools
ALLOWED_TOOLS = {"read_file", "write_outline", "check_outline", "build_deck"}


def create_budget_middleware(session: GenerationSession):

    @wrap_model_call
    def budget(request, handler):
        session.count_model_call()
        enabled = [t for t in request.tools if getattr(t, "name", None) in ALLOWED_TOOLS]
        response = handler(request.override(tools=enabled))
        _trace_model_reply(session, response.result)
        return response

    return budget


def create_guard_middleware(session: GenerationSession):

    @wrap_tool_call
    def guard(request, handler):
        call = request.tool_call
        name, args = call["name"], call["args"]
        with session.lock:
            try:
                ensure(name in ALLOWED_TOOLS, "Tool disabled", DeckError)
                if name == "read_file":
                    ensure(args.get("file_path") == SKILL_VIRTUAL_PATH, "Only the assigned skill is readable",
                           DeckError)
                response = handler(request)
                if getattr(response, "status", "") == "error":
                    # argument-schema failures come back as error messages instead of exceptions
                    session.trace.event("rejected", tool=name, error=str(response.content)[-600:])
                elif name == "read_file":
                    _confirm_full_skill_read(session, str(response.content))
                return response
            except Exception as e:
                message = safe_error(e)
                session.trace.event("rejected", tool=name, error=message)
                return ToolMessage(content=json.dumps({"status": "failed", "error": message}, ensure_ascii=False),
                                   tool_call_id=call["id"], status="error")

    return guard


def _trace_model_reply(session: GenerationSession, messages: list) -> None:
    for message in messages:
        requested = [call["name"] for call in getattr(message, "tool_calls", [])]
        malformed = [str(call.get("error", ""))[:200] for call in getattr(message, "invalid_tool_calls", [])]
        session.trace.event("model_reply", number=session.model_calls, tool_calls=requested,
                            invalid_tool_calls=malformed)


def _confirm_full_skill_read(session: GenerationSession, content: str) -> None:
    path = resolve_inside(WORKSPACE_DIR, SKILL_VIRTUAL_PATH.lstrip("/"))
    lines = [line for line in path.read_text("utf-8").strip().splitlines() if line.strip()]
    ensure(all(line in content for line in lines), "Read the full skill", DeckError)
    session.mark_skill_read(sha256_file(path))
