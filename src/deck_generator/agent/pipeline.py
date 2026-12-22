from __future__ import annotations

import json

import yaml
from langchain_core.language_models import BaseChatModel

from deck_generator.agent.errors import safe_error
from deck_generator.agent.factory import create_deck_agent
from deck_generator.agent.session import GenerationSession
from deck_generator.const import AGENT_RECURSION_LIMIT, EXPORT_PDF, SKILL_NAME, SKILL_VIRTUAL_PATH, WORKSPACE_DIR
from deck_generator.core import SpecError, ensure, resolve_inside
from deck_generator.deck import PdfExporter, run_smoke_check
from deck_generator.examples import check_snippets_match_catalog, run_local_examples
from deck_generator.llm import create_chat_model, describe_model
from deck_generator.logging_utils import get_logger
from deck_generator.spec import Brief, Source, load_brief, load_snippets, load_sources

logger = get_logger(__name__)


def build_brief_prompt(brief: Brief, sources: dict[str, Source], snippets: dict[str, str]) -> str:
    """The brief, source summaries and reviewed snippets; never a prepared outline."""
    payload = {"brief": brief.model_dump(), "sources": {sid: sources[sid].fact for sid in brief.allowed_sources},
               "snippets": snippets}
    return "Generate the requested deck now. Read the full matching skill first.\n" + json.dumps(payload,
                                                                                                ensure_ascii=False)


def check_skill_header() -> None:
    text = resolve_inside(WORKSPACE_DIR, SKILL_VIRTUAL_PATH.lstrip("/")).read_text("utf-8")
    header = yaml.safe_load(text.split("---")[1])
    ensure(header.get("name") == SKILL_NAME and header.get("description"), "Skill header", SpecError)


def generate(model: BaseChatModel | None = None, model_label: str | None = None) -> dict:
    """Run the full Deep Agent flow once; the session decides success, never the model."""
    model_label = model_label or describe_model()
    exporter = PdfExporter() if EXPORT_PDF else None
    brief, sources = load_brief(), load_sources()
    session = GenerationSession(model_label, brief=brief, sources=sources, exporter=exporter)
    try:
        check_skill_header()
        check_snippets_match_catalog()
        session.trace.event("preflight", sample=run_smoke_check(sources), local=run_local_examples())
        agent = create_deck_agent(model or create_chat_model(), session)
        prompt = build_brief_prompt(brief, sources, load_snippets())
        for _ in agent.stream({"messages": [{"role": "user", "content": prompt}]},
                              {"recursion_limit": AGENT_RECURSION_LIMIT}, stream_mode="updates"):
            if not session.can_continue:
                break
        return session.finish()
    except Exception as e:
        logger.exception("Generation failed.", extra={"extra_data": {"run": session.folder.name}})
        return session.finish(safe_error(e))
