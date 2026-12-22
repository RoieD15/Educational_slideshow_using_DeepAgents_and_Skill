"""Regenerate reports/verification.json and reports/failure_cases.json from the current submission."""
from _report import print_report

from deck_generator.const import DECK_FILE_NAME, OUTLINE_FILE_NAME, REPORTS_DIR
from deck_generator.core import write_json
from deck_generator.evidence import run_failure_cases
from deck_generator.submission import submitted_attempt, verify_submission

if __name__ == "__main__":
    REPORTS_DIR.mkdir(exist_ok=True)
    verification = verify_submission()
    write_json(REPORTS_DIR / "verification.json", verification)
    attempt = submitted_attempt()
    failures = run_failure_cases(attempt / OUTLINE_FILE_NAME, attempt / DECK_FILE_NAME)
    write_json(REPORTS_DIR / "failure_cases.json", failures)
    print_report({"status": "passed", "verification": verification["status"], "rejected": failures["rejected"]})
