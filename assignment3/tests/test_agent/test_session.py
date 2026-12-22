from unittest.mock import MagicMock

import pytest

from deck_generator.const import MAX_MODEL_CALLS
from deck_generator.core import BudgetError, BuildError, SpecError


def _failing_builder():
    return MagicMock(side_effect=BuildError("Injected export failure"))


def _run_failed_attempts(session, outline, attempts: int):
    for index in range(attempts):
        if index:
            slide = dict(outline["slides"][0], title=f"ארבע רמות, תיקון מספר {index}")
            session.write_outline([slide], reason="Injected change for retry test")
        session.check_outline()
        session.build_deck("outline.json", "deck.pptx")


def test_unread_skill_blocks_writing(session):
    with pytest.raises(SpecError, match="Read skill"):
        session.write_outline([{}])


def test_unread_skill_leaves_no_outline(session):
    with pytest.raises(SpecError):
        session.write_outline([{}])
    assert not session.outline_path.exists()


def test_build_requires_checked_revision(ready_session):
    with pytest.raises(SpecError, match="check_outline"):
        ready_session.build_deck("outline.json", "deck.pptx")


def test_build_rejects_other_names(ready_session):
    ready_session.check_outline()
    with pytest.raises(SpecError, match="Use outline.json"):
        ready_session.build_deck("../outline.json", "deck.pptx")


def test_repair_needs_reason(ready_session, outline):
    ready_session._builder = _failing_builder()
    _run_failed_attempts(ready_session, outline, 1)
    with pytest.raises(SpecError, match="Explain the repair"):
        ready_session.write_outline([outline["slides"][0]])


def test_failed_build_reports_error(ready_session, outline):
    ready_session._builder = _failing_builder()
    ready_session.check_outline()
    assert ready_session.build_deck("outline.json", "deck.pptx")["error"] == "Injected export failure"


def test_fourth_build_refused(ready_session, outline):
    ready_session._builder = _failing_builder()
    _run_failed_attempts(ready_session, outline, 3)
    with pytest.raises(BudgetError, match="No more builds"):
        ready_session.build_deck("outline.json", "deck.pptx")


def test_exhausted_run_finishes_failed(ready_session, outline):
    ready_session._builder = _failing_builder()
    _run_failed_attempts(ready_session, outline, 3)
    assert ready_session.finish()["status"] == "failed"


def test_each_attempt_keeps_its_report(ready_session, outline):
    ready_session._builder = _failing_builder()
    _run_failed_attempts(ready_session, outline, 3)
    assert len(list(ready_session.folder.glob("attempt-*/checks.json"))) == 3


def test_model_call_budget(session):
    session.model_calls = MAX_MODEL_CALLS
    with pytest.raises(BudgetError, match="Model call limit"):
        session.count_model_call()


def test_batch_size_limit(ready_session, outline):
    with pytest.raises(SpecError, match="Send 1"):
        ready_session.write_outline(outline["slides"][:7])


def _fake_build(spec_path, output_name, *, root, **_):
    (root / output_name).write_bytes(b"x")
    return {"status": "passed"}


def test_successful_build_marks_done(ready_session):
    ready_session._builder = _fake_build
    ready_session.check_outline()
    ready_session.build_deck("outline.json", "deck.pptx")
    assert ready_session.done is True


def test_successful_build_records_hash(ready_session):
    ready_session._builder = _fake_build
    ready_session.check_outline()
    assert "pptx_sha256" in ready_session.build_deck("outline.json", "deck.pptx")


def test_unknown_source_rejected_on_write(ready_session, outline):
    with pytest.raises(SpecError, match="unknown sources"):
        ready_session.write_outline([dict(outline["slides"][1], sources=["DIRECT"])])
