"""Course-assistant examples shown on the slides; function bodies are projected verbatim into snippets."""
from __future__ import annotations

from pathlib import Path
from typing import TypedDict

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

catalog = {"AI101": "Python", "DB201": "SQL"}


@tool
def course_lookup(code: str) -> str:
    """Look up a prerequisite."""
    return catalog.get(code.upper(), "Unknown course")


def direct() -> str:
    data = {"code": "AI101"}
    return course_lookup.invoke(data)


def manual(llm: BaseChatModel) -> str:
    msg = HumanMessage("Prerequisite for AI101?")
    req = llm.bind_tools([course_lookup]).invoke([msg])
    history = [msg, req]
    for call in req.tool_calls:
        if call["name"] != "course_lookup":
            raise ValueError("Unknown tool")
        value = course_lookup.invoke(call["args"])
        history.append(ToolMessage(
            content=value, tool_call_id=call["id"]))
    reply = llm.invoke(history) if req.tool_calls else req
    return reply.text


class State(TypedDict, total=False):
    code: str
    fact: str
    answer: str


def lookup(state: State) -> State:
    return {"fact": course_lookup.invoke({"code": state["code"]})}


def route(state: State) -> str:
    return "miss" if state["fact"] == "Unknown course" else "hit"


def hit(state: State) -> State:
    return {"answer": state["fact"]}


def miss(state: State) -> State:
    return {"answer": "Check the course code"}


def graph(code: str = "AI101") -> str:
    g = StateGraph(State)
    g.add_node("lookup", lookup)
    g.add_node("hit", hit)
    g.add_node("miss", miss)
    g.add_edge(START, "lookup")
    g.add_conditional_edges("lookup", route,
                            ["hit", "miss"])
    g.add_edge("hit", END)
    g.add_edge("miss", END)
    final = g.compile().invoke({"code": code})
    return final["answer"]


def chat(llm: BaseChatModel) -> str:
    agent = create_agent(
        model=llm, tools=[course_lookup],
        checkpointer=InMemorySaver(),
        system_prompt="Use the catalog for facts.")
    cfg = {"configurable": {"thread_id": "a"}}
    q = HumanMessage("Prerequisite for AI101?")
    agent.invoke({"messages": [q]}, cfg)
    follow = HumanMessage("Which course was it?")
    reply = agent.invoke({"messages": [follow]}, cfg)
    return reply["messages"][-1].text


def guide(llm: BaseChatModel, folder: Path) -> str:
    fs = FilesystemBackend(
        root_dir=folder, virtual_mode=True)
    agent = create_deep_agent(
        model=llm, tools=[course_lookup],
        backend=fs, skills=["/skills/"])
    q = HumanMessage(
        "Check AI101 with course_lookup. Write its "
        "prerequisite to /guide.md.")
    agent.invoke({"messages": [q]},
                 {"recursion_limit": 20})
    return (folder / "guide.md").read_text("utf-8")
