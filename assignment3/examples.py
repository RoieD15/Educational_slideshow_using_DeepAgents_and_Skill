"""Educational adaptations of lecture 5 and Labs 1–4. No network on import.
Only trusted local functions are executed. Slide code is never evaluated.
"""
import inspect
from textwrap import dedent
from typing import TypedDict

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

catalog = {"AI101": "Python", "DB201": "SQL"}


@tool
def course_lookup(code: str) -> str:
    """Look up a prerequisite."""
    return catalog.get(code.upper(), "Unknown course")


def direct():
    data = {"code": "AI101"}
    return course_lookup.invoke(data)


def manual(llm):
    msg = HumanMessage("Prerequisite for AI101?")
    req = llm.bind_tools([course_lookup]).invoke([msg])
    history = [msg, req]
    for call in req.tool_calls:
        if call["name"] != "course_lookup":
            raise ValueError("Unknown tool")
        value = course_lookup.invoke(call["args"])
        history.append(ToolMessage(
            content=value, tool_call_id=call["id"]))
    return llm.invoke(history) if req.tool_calls else req


class State(TypedDict, total=False):
    code: str
    fact: str
    answer: str


def lookup(state):
    return {"fact": course_lookup.invoke({"code": state["code"]})}


def route(state):
    return "miss" if state["fact"] == "Unknown course" else "hit"


def hit(state):
    return {"answer": state["fact"]}


def miss(state):
    return {"answer": "Check the course code"}


def graph(code="AI101"):
    g = StateGraph(State)
    g.add_node("lookup", lookup)
    g.add_node("hit", hit)
    g.add_node("miss", miss)
    g.add_edge(START, "lookup")
    g.add_conditional_edges("lookup", route,
                            ["hit", "miss"])
    g.add_edge("hit", END)
    g.add_edge("miss", END)
    return g.compile().invoke({"code": code})


def chat(llm):
    agent = create_agent(
        model=llm, tools=[course_lookup],
        checkpointer=InMemorySaver(),
        system_prompt="Use the catalog for facts.")
    cfg = {"configurable": {"thread_id": "a"}}
    q = HumanMessage("Prerequisite for AI101?")
    agent.invoke({"messages": [q]}, cfg)
    follow = HumanMessage("Which course was it?")
    return agent.invoke({"messages": [follow]}, cfg)


def guide(llm, folder):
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


def snippets():
    """Project reviewed functions into readable, syntactically complete excerpts."""
    def body(f):
        return dedent(inspect.getsource(f).split("\n", 1)[1]).strip().replace("\nreturn ", "\nresult = ")

    return {
        "direct": inspect.getsource(course_lookup.func).strip() + "\n\n" + body(direct),
        "manual": body(manual),
        "graph": body(graph).replace('{"code": code}', '{"code": "AI101"}'),
        "chat": body(chat),
        "guide": body(guide),
    }


def check_examples():
    assert direct() == "Python"
    assert course_lookup.invoke({"code": "db201"}) == "SQL"
    assert course_lookup.invoke({"code": "ZZ999"}) == "Unknown course"
    assert graph() == {"code": "AI101", "fact": "Python", "answer": "Python"}
    assert graph("DB201")["answer"] == "SQL"
    assert graph("ZZ999")["answer"] == "Check the course code"
    return {"direct": direct(), "graph": [graph(c) for c in ("AI101", "DB201", "ZZ999")]}


if __name__ == "__main__":
    print(check_examples())
