# Changes compared with Lab 4

| Part | In the lab | Here |
|---|---|---|
| Work split | A lead agent delegates to a slide-maker sub-agent | One agent writes the outline, reads errors and calls the builder. There is a single spec, so nothing needs coordinating |
| Skill | `fleet-slide` describes one recommendation slide | `four-levels-he-deck` covers four levels, goals, comparison, examples, notes, sources and repairs |
| Build | Every `build_slide` call creates a new presentation and overwrites the file | One `build_deck` call adds all slides to one presentation, saves once, and refuses to overwrite |
| Code on slides | Separate examples per lab | Excerpts of the functions in `examples/catalog.py`, all on the same course catalog. Text from the model is never executed |
| Checks | A "saved" message from the tool | The files are reopened and compared with the outline, the PDF is exported and checked, and every attempt keeps its own report |

## Development notes

- The first version used a flat set of scripts. It was split into a package by role, and earlier generation output was discarded and produced again.
- Tool-call round trips with Gemini 3 models fail through an OpenAI-compatible client because the thought signature is lost, so the `gemini` provider uses `langchain-google-genai`.
- Rejected slides used to reach the model without a reason, because the tool node drops errors raised by Pydantic inside a tool. The session now reports the slide, the rule and the limit, and the next attempts converge.
- `check_outline` lists every problem at once, slides are kept in lecture order, and the skill holds a short list of facts per level.
- The limit of model calls is 30. With 20, the small free model finished the outline but had no call left for the build.
- `write_outline` has a typed schema instead of a list of plain dictionaries.
- After a page review, content errors were fixed at their source and not on the slides. The skill now lists what each mechanism slide must explain, and `check_outline` rejects a slide that leaves it out. Known wrong claims and spelling slips are rejected with a reason.
- Several full runs were compared before the submitted one. A run with `gemini-3.5-flash-lite` and one with `gemini-3.5-flash` passed the file checks but were not submitted after reading the slides; what they got wrong became rules in the skill or in the checks. A third run stopped at the daily quota. The submitted run uses `gemini-3.7-flash`.
- `result` in every code example is now the answer text, so the output on the slide matches the code. The `direct` and `graph` slides label it as measured, the others as expected.
- Each injected failure in `reports/failure_cases.json` also records the corrected version passing the check.
- `tests/fixtures/valid_outline.json` is an earlier outline, used only by the tests. The agent never sees it.

## What is automatic and what is not

Templates, colours, the JSON schema, the source list, the code examples and the tests were prepared in advance, outside the agent run. Slide text, notes, order and source choice come from the agent. No slide was edited after a build.

## Original code, adaptation and new examples

| Kind | Where |
|---|---|
| Original idea from the course | One `Presentation` per slide in `slide_kit.py`, the `SKILL.md` format, and the text-box helper approach |
| Adapted | The course catalog from Lecture 5, and the tool loop, graph, agent and deep-agent patterns from Labs 1-4, in `examples/catalog.py` |
| New | The outline schema, the multi-slide builder, the right-to-left layout, all checks, the trace and the repair limits |

## Attribution

The pattern comes from Lab 4 of Ed Donner's course (`slide_kit.py` and the `fleet-slide` skill), linked by commit in `inputs/sources.json`, with the licence in `LICENSE-Labs.txt`. The catalog examples adapt Lecture 5 and Labs 1-4.
