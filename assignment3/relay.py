"""Optional live transport for a tool-using LLM hosted outside the Python process.

The host receives the current request via stdout and answers via stdin. There
is no stored reply, predetermined slide data or simulated tool result here.
The ordinary unattended provider is ChatOpenAI (see agent.py).
"""
import json
from uuid import uuid4
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool


class LiveRelay(BaseChatModel):
    @property
    def _llm_type(self):
        return "external-live-json"

    def bind_tools(self, tools, **kwargs):
        return self.bind(tools=[convert_to_openai_tool(t)["function"] for t in tools])

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        # Delta transport: the external session retains previous turns.
        first = not any(m.type == "ai" for m in messages)
        request = {"message": messages[-1].content}
        if first:
            request["tools"] = kwargs["tools"]
            request["system"] = messages[0].content
        print(json.dumps(request, ensure_ascii=False), flush=True)
        reply = json.loads(input())
        if "name" in reply:
            msg = AIMessage(content="", tool_calls=[dict(name=reply["name"],
                            args=reply["args"], id=uuid4().hex)])
        else:
            msg = AIMessage(content=reply["content"])
        return ChatResult(generations=[ChatGeneration(message=msg)])
