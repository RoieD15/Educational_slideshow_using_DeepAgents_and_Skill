import pytest

from deck_generator.evidence import run_failure_cases


@pytest.fixture(scope="module")
def failure_report(built_deck):
    return run_failure_cases(built_deck / "outline.json", built_deck / "deck.pptx")


def _rejected(report: dict, case: str) -> str:
    return next(c["rejected"] for c in report["injected_failures"] if c["case"] == case)


def test_all_injected_failures_rejected(failure_report):
    assert failure_report["rejected"] == 17


def test_missing_level_case(failure_report):
    assert _rejected(failure_report, "Missing level 3 at constant count") .startswith("Missing content for level 3")


def test_output_outside_folder_case(failure_report):
    assert _rejected(failure_report, "Output path outside the run folder: ../escape.pptx") == "Unsafe output name"


def test_layout_violation_case(failure_report):
    assert _rejected(failure_report, "Out-of-bounds shape").startswith("5: out of bounds")


@pytest.mark.parametrize(("case", "field", "value"), [
    ("Missing level 3 at constant count", "levels", [1, 2, 3, 4]),
    ("Output path outside the run folder: ../escape.pptx", "inside_run_folder", True),
    ("Out-of-bounds shape", "bounds", True),
])
def test_corrected_version_passes(failure_report, case, field, value):
    after_fix = next(c["after_fix"] for c in failure_report["injected_failures"] if c["case"] == case)
    assert (after_fix["status"], after_fix[field]) == ("passed", value)


def test_original_deck_still_passes(failure_report):
    assert failure_report["original_rechecked"]["slides"] == 23
