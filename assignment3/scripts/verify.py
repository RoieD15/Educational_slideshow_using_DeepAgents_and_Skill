"""Check the submitted run: trace, budgets, hashes, deck layout and PDF text. No model, no LibreOffice."""
from _report import print_report

from deck_generator.submission import verify_submission

if __name__ == "__main__":
    print_report(verify_submission())
