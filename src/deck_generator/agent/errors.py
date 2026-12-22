from __future__ import annotations

from pydantic import ValidationError

from deck_generator.const import BASE_DIR
from deck_generator.core import DeckError

_MAX_ERROR_CHARS = 1500


def safe_error(error: Exception) -> str:
    """Error text the model may see: our own messages and schema errors, never raw tracebacks or local paths."""
    if isinstance(error, ValidationError):
        return str([(item["loc"], item["msg"]) for item in error.errors(include_input=False)])[:_MAX_ERROR_CHARS]
    if isinstance(error, (DeckError, KeyError, SyntaxError)):
        return str(error).replace(str(BASE_DIR), ".")[:_MAX_ERROR_CHARS]
    return type(error).__name__
