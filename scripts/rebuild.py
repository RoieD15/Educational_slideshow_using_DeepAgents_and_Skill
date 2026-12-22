"""Rebuild the deck from submission/outline.json without any model (EXPORT_PDF=false skips LibreOffice)."""
from _report import print_report

from deck_generator.submission import rebuild_from_submission

if __name__ == "__main__":
    print_report(rebuild_from_submission())
