from __future__ import annotations

import re
from pathlib import Path, PureWindowsPath

from deck_generator.const import MAX_SPEC_BYTES
from deck_generator.core.exceptions import PathError, ensure

_OUTPUT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,60}\.pptx")


def resolve_inside(root: Path, relative: str) -> Path:
    """Resolve a relative path and refuse anything that lands outside root, symlinks included."""
    ensure(
        isinstance(relative, str) and relative and "\\" not in relative
        and not PureWindowsPath(relative).drive and not Path(relative).is_absolute()
        and ".." not in Path(relative).parts,
        "Relative path required", PathError,
    )
    root = root.resolve()
    path = (root / relative).resolve()
    ensure(path != root and path.is_relative_to(root), "Outside workspace", PathError)
    return path


def validate_output_name(output_name: str) -> None:
    ensure(isinstance(output_name, str) and _OUTPUT_NAME.fullmatch(output_name), "Unsafe output name", PathError)


def resolve_build_paths(root: Path, spec_path: str, output_name: str) -> tuple[Path, Path]:
    validate_output_name(output_name)
    spec, output = resolve_inside(root, spec_path), resolve_inside(root, output_name)
    ensure(spec.suffix == ".json" and spec.is_file() and spec.stat().st_size < MAX_SPEC_BYTES,
           f"Expected a local JSON spec under {MAX_SPEC_BYTES // 1000} KB", PathError)
    ensure(not output.exists(), "Refusing to overwrite an existing deck", PathError)
    return spec, output
