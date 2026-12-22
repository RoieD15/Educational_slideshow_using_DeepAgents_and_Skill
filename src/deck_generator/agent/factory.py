from __future__ import annotations

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from deepagents.middleware.filesystem import FilesystemPermission
from langchain_core.language_models import BaseChatModel

from deck_generator.agent.middleware import create_budget_middleware, create_guard_middleware
from deck_generator.agent.session import GenerationSession
from deck_generator.agent.tools import create_tools
from deck_generator.const import SKILL_NAME, SKILL_VIRTUAL_PATH, WORKSPACE_DIR

SYSTEM_PROMPT = (
    f"Use {SKILL_NAME}. Read its complete SKILL.md first via read_file at {SKILL_VIRTUAL_PATH}. "
    "Use one tool per turn. Author new Hebrew content from the brief. "
    "Use write_outline, check_outline and build_deck. No other actions. "
    "Stop after successful build or exhausted attempts."
)


def create_deck_agent(model: BaseChatModel, session: GenerationSession):
    return create_deep_agent(
        model=model,
        tools=create_tools(session),
        backend=FilesystemBackend(root_dir=WORKSPACE_DIR, virtual_mode=True),
        skills=["/skills/"],
        permissions=[FilesystemPermission(operations=["write"], paths=["/**"], mode="deny")],
        middleware=[create_budget_middleware(session), create_guard_middleware(session)],
        system_prompt=SYSTEM_PROMPT,
    )
