# Page review

Run `c74b30fe4616`, attempt 1. All 23 pages of the exported PDF were rendered and checked. The deck was not opened in Microsoft PowerPoint.

| Slides | Checked | Result |
|---|---|---|
| 1-3 | Title fit, arrow direction, right-to-left order | Clean |
| 4-7 | Tool code, indentation, brackets, input and output labels | Clean |
| 8-10 | Graph code, English names inside Hebrew | Layout clean, wording issues on slide 8 |
| 11-13 | Two calls on one thread, memory limit | Clean |
| 14-16 | File path in the code, long titles | Layout clean, wording issue on slide 14 |
| 17 | All five rows, API names whole, column order | Clean |
| 18-23 | Text fit, page numbers, sources | Layout clean, spelling slip on slide 21 |

## Remaining wording issues

Slides are not edited after a build, so these stay until the next generation.

- Slide 8: the model does not manage the state and edges, the graph does. The thread ID is translated literally.
- Slide 14: the virtual file backend limits paths. It is not an isolated or secure sandbox, as `README.md` also notes.
- Slide 21: a spelling slip in the word for fonts.
- Slide 19, speaker notes: one garbled word.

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

## Injected failures

`failure_cases.json` lists every injected fault, what the check reported and how it is handled. The three main ones: a missing level is caught before any build, an output path outside the run folder is refused before writing, and a shape moved off the slide is found when the saved file is reopened.
