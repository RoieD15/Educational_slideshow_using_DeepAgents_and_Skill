# Hebrew teaching deck with a Deep Agent and a Skill

Assignment 3. A Deep Agent reads a brief and a `SKILL.md`, writes a structured outline, and calls a tool that builds a 23-slide Hebrew PowerPoint about the four LangChain abstraction levels. Python code validates the outline, builds the deck once, reopens it, exports a PDF and checks both files.

To read the result, open `deck.pptx` (speaker notes included) or `deck.pdf` in the `submission/attempt-N/` folder named in [submission/run.json](submission/run.json).

## Where things are

| Path | What it is |
|---|---|
| [assignment_03.ipynb](assignment_03.ipynb) | Notebook that runs the whole flow |
| [inputs/](inputs/) | `brief.json`, `sources.json`, and the reviewed code snippets |
| [workspace/skills/four-levels-he-deck/SKILL.md](workspace/skills/four-levels-he-deck/SKILL.md) | The skill the agent reads during the run |
| [src/deck_generator/](src/deck_generator/) | `agent` (tools, limits, trace), `spec` (schema and validation), `deck` (builder, export, checks), `examples`, `llm` |
| [scripts/](scripts/) | Entry points |
| [submission/](submission/) | Final outline, trace, run report, and every build attempt |
| [reports/](reports/) | Test output, verification, injected failures, page review |
| [tests/](tests/) | pytest suite |
| [changes.md](changes.md) | What changed compared with Lab 4, and attribution |

## Install

Run every command from inside `assignment3/`. You need Python 3.12 and [uv](https://docs.astral.sh/uv/):

```bash
cd assignment3
uv sync
```

Or with pip, inside a virtual environment:

```bash
pip install -r requirements.txt
pip install --no-deps -e .
```

Tested with Python 3.12.0 and 3.12.16, deepagents 0.6.8, langchain 1.3.4, langgraph 1.2.4, langchain-google-genai 4.2.5, python-pptx 1.0.2 and LibreOffice 26.8.3 and 26.8.4. The submitted deck was written by `gemini-3.7-flash`. `uv.lock` pins everything else.

PDF export needs [LibreOffice](https://www.libreoffice.org/). It is found on `PATH` or in its default folder; otherwise set `SOFFICE` in `.env`. Reading or verifying the submitted files does not need it.

## Run without a model

No API key and no cost.

```bash
uv run python scripts/verify.py     # check the submitted run, hashes, deck and PDF
uv run python scripts/rebuild.py    # rebuild the deck from submission/outline.json
uv run pytest
```

`rebuild.py` writes to `workspace/rebuilds/` and never touches `submission/`. Set `EXPORT_PDF=false` to skip the PDF.

## Run the agent

Copy `.env.example` to `.env`, fill in the key for your provider, then:

```bash
uv run python scripts/generate.py       # new run in workspace/runs/<id>/
uv run python scripts/submit_run.py     # copy the latest passed run into submission/
uv run python scripts/write_reports.py  # refresh reports/
```

| Variable | Meaning |
|---|---|
| `LLM_PROVIDER` | `gemini` (default), `groq` or `openai` |
| `LLM_MODEL` | A model with tool calling that your key can use |
| `GOOGLE_API_KEY`, `GROQ_API_KEY`, `OPENAI_API_KEY` | Only the key of the chosen provider is needed |
| `LLM_REQUESTS_PER_SECOND` | Client-side pace, to stay inside free-tier quotas |
| `MAX_MODEL_CALLS`, `MAX_BUILDS` | Run limits: 30 model calls, 3 builds (the first and two repairs) |
| `EXPORT_PDF`, `SOFFICE` | PDF export switch and LibreOffice path |

## How a run works

1. Preflight: a one-slide deck is built and reopened, and the local examples are executed.
2. The agent must read the full `SKILL.md` before it may write anything.
3. `write_outline` takes up to six slides per call. A bad slide rejects the batch, with the reason for each slide.
4. `check_outline` validates the whole outline: levels, sections, notes, sources, code syntax.
5. `build_deck` creates one presentation in a new `attempt-N/` folder, saves once, reopens it, exports the PDF and checks both.
6. On failure the agent gets the error and may repair twice. When a limit is reached the run ends as `failed`, with the remaining error in `run.json`.

Every step is written to `trace.jsonl`. No model judges the result; only the file checks do.

## Known limits

- The free Groq tier is too small for this prompt (8,000 tokens per minute).
- The free Gemini tier may allow only 20 requests a day per model; a run stops as `failed` when the quota ends. The submitted run used 7 model calls.
- Smaller models such as `gemini-3.5-flash-lite` can finish a run, but their Hebrew was weaker. The page review and the remaining wording notes are in [reports/review.md](reports/review.md).
- Only the `direct` and `graph` examples are executed. `manual`, `chat` and `guide` need a model and are labelled as illustrations with expected output on their slides. The two executed ones are labelled as measured output.
- Automatic checks do not prove that the text is factually right or looks the same on every computer. Review the pages after each build.
- The agent can only read the skill and call three tools, but this is not an operating-system sandbox.
