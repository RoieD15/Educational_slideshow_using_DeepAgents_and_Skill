from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class TraceLog:
    """Append-only JSON Lines record of a run; kept as submission evidence."""

    def __init__(self, path: Path):
        self._path = path

    @property
    def path(self) -> Path:
        return self._path

    def event(self, action: str, **data: Any) -> None:
        entry = {"time": datetime.now(timezone.utc).isoformat(), "action": action, **data}
        with self._path.open("a", encoding="utf-8", newline="\n") as file:
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")
