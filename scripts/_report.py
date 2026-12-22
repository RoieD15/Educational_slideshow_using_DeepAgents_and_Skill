from __future__ import annotations

import json
import sys


def print_report(report: dict) -> None:
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if report.get("status") == "passed" else 1)
