# Page review

Run `bdcef55f1ce5`, attempt 1, written by `gemini-3.7-flash`. All 23 pages of the exported PDF were rendered and checked, and all slide text and speaker notes were read. The deck was not opened in Microsoft PowerPoint.

| Slides | Checked | Result |
|---|---|---|
| 1-3 | Title fit, arrow direction, right-to-left order | Clean |
| 4-7 | What the model returns, who runs the tool, code, indentation, brackets | Clean |
| 8-10 | Nodes, partial update, conditional edge, answer for ZZ999 | Clean |
| 11-13 | Loop, `checkpointer` and `thread_id`, two calls on one thread | Clean |
| 14-16 | Planning, files, Skills, delegation, file path in the code | Layout clean, wording note on slide 16 |
| 17 | All five rows, API names whole, column order | Clean |
| 18-23 | Text fit, page numbers, sources | Layout clean, wording note on slide 23 |

## Remaining wording notes

Slides are not edited after a build, so these stay in this version.

- Slide 16: "the agent verifies that it follows the instructions" is stronger than the example shows. In the example only the code reads the file back; checking the result is the developer's job, as the limitation on the same slide says.
- Slide 23: `KIT` and `FLEET` are described as providing the build tools. They are the course originals that the builder and the skill were adapted from; see `changes.md`.

## What earlier runs showed

| Seen on a page | Now enforced by |
|---|---|
| A long cover title wrapped into the subtitle | 32-character limit for the cover title |
| An open bracket in a title | Balanced-bracket check |
| Arabic and Greek letters inside Hebrew words | Only Hebrew and Latin letters are accepted |
| `/guide.md` and `@tool` shown with the symbol on the wrong side | No leading `/` or `@` inside Hebrew text |
| Invented code in the input field | Input must be the question or data, not code |
| A cover titled only "cover" | The cover title must name the topic |
| Slides saved out of order could not be moved | The outline is kept in lecture order |
| A mechanism slide without nodes, edges or who runs the tool | Required explanations per level in `check_outline` |
| The model described as managing the graph state | `ChatOpenAI` rows only on level 1 |
| The virtual folder called isolated and secure | Wording check with the reason |
| A tool call matched by a conversation ID | Level 1 must use the tool call ID |
| ZZ999 described as an error | Wording check with the reason |
| An answer shown as the output of code that returned a whole state | `result` is the answer text; measured and expected output have separate labels |
| English words glued to a Hebrew prefix | A Hebrew hyphen is required |

## Injected failures

`failure_cases.json` lists every injected fault, what the check reported, how it is handled, and the corrected version passing the same check. The three main ones: a missing level is caught before any build, an output path outside the run folder is refused before writing, and a shape moved off the slide is found when the saved file is reopened.
