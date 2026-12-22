from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Any


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    # fixed line endings, so recorded hashes still match after a checkout on another system
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def sha256_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()
