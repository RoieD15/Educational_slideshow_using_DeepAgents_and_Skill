"""Copy the latest passed run from workspace/runs/ into submission/ (replaces the current submission)."""
from _report import print_report

from deck_generator.submission import latest_passed_run, promote_run

if __name__ == "__main__":
    run = latest_passed_run()
    if run is None:
        print_report({"status": "failed", "error": "No passed run in workspace/runs"})
    print_report({"status": "passed", "run": run, "submission": str(promote_run(run))})
