import os
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv(usecwd=True), override=False)

BASE_DIR = Path(__file__).resolve().parents[2]

# Paths
INPUTS_DIR = Path(os.getenv("INPUTS_DIR", str(BASE_DIR / "inputs")))
BRIEF_FILE = INPUTS_DIR / "brief.json"
SOURCES_FILE = INPUTS_DIR / "sources.json"
SNIPPETS_FILE = INPUTS_DIR / "snippets.json"
WORKSPACE_DIR = Path(os.getenv("WORKSPACE_DIR", str(BASE_DIR / "workspace")))
RUNS_DIR_NAME = "runs"
REBUILDS_DIR_NAME = "rebuilds"
SKILL_VIRTUAL_PATH = "/skills/four-levels-he-deck/SKILL.md"
SKILL_NAME = "four-levels-he-deck"
SUBMISSION_DIR = Path(os.getenv("SUBMISSION_DIR", str(BASE_DIR / "submission")))
REPORTS_DIR = Path(os.getenv("REPORTS_DIR", str(BASE_DIR / "reports")))
OUTLINE_FILE_NAME = "outline.json"
DECK_FILE_NAME = "deck.pptx"

# Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_FILE = os.getenv("LOG_FILE", str(BASE_DIR / "logs" / "deck_generator.jsonl"))  # empty = no file logging
LOG_FILE_MAX_BYTES = int(os.getenv("LOG_FILE_MAX_BYTES", "10485760"))  # 10 MB
LOG_FILE_BACKUP_COUNT = int(os.getenv("LOG_FILE_BACKUP_COUNT", "5"))

# LLM
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini")  # Options: "gemini", "groq", "openai"
LLM_MODEL = os.getenv("LLM_MODEL", "")  # required for generation, set it in .env
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "120"))
LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "6"))
LLM_REQUESTS_PER_SECOND = float(os.getenv("LLM_REQUESTS_PER_SECOND", "0.05"))  # 0 = no client-side limit
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_BASE_URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# Agent limits
MAX_MODEL_CALLS = int(os.getenv("MAX_MODEL_CALLS", "30"))
MAX_BUILDS = int(os.getenv("MAX_BUILDS", "3"))  # first build + 2 repairs
MAX_SLIDES_PER_WRITE = int(os.getenv("MAX_SLIDES_PER_WRITE", "6"))
AGENT_RECURSION_LIMIT = int(os.getenv("AGENT_RECURSION_LIMIT", "100"))
MAX_SPEC_BYTES = int(os.getenv("MAX_SPEC_BYTES", "400000"))

# Export
SOFFICE = os.getenv("SOFFICE", "")  # empty = look up soffice / libreoffice on PATH
EXPORT_PDF = os.getenv("EXPORT_PDF", "true").lower() == "true"
PDF_EXPORT_TIMEOUT_SECONDS = int(os.getenv("PDF_EXPORT_TIMEOUT_SECONDS", "100"))

# Deck layout
SLIDE_WIDTH_IN = 13 + 1 / 3
SLIDE_HEIGHT_IN = 7.5
MIN_SLIDE_COUNT = 20
MAX_SLIDE_COUNT = 24
MIN_FONT_PT = 12
MIN_CODE_FONT_PT = 16
NOTES_MIN_WORDS = 20
NOTES_MAX_WORDS = 60
