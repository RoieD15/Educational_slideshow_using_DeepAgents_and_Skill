import pytest

from deck_generator.core import write_json

from deck_generator.agent import GenerationSession


@pytest.fixture
def session(tmp_path, brief, sources) -> GenerationSession:
    return GenerationSession("unit test", workspace=tmp_path, brief=brief, sources=sources)


@pytest.fixture
def ready_session(session, outline) -> GenerationSession:
    session.skill_read = True
    write_json(session.outline_path, outline)
    return session
