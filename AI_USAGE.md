# How AI was used

This log records how AI tools were used to build OrthoStudyModel, for transparency. Clinical
definitions, landmark meanings, formulas, reference values and every decision on behaviour were made
by the author. AI output was reviewed by the author and checked against reference results before use.

| Period | Tool | What the AI did | What the author did |
|---|---|---|---|
| Before 2026-12-15 | ChatGPT (OpenAI), free version | Helped to write the first, single-file add-ons | Specified them, tested them on models, revised and corrected most of the code |
| 2026-12-15 to 2026-12-16 | Claude Code (Anthropic), Claude Opus 5.5 | Moved the add-ons into one package with tests, without changing the results; wrote new tools, tests and the manual | Decided on every change, gave the definitions and the reference results, checked the results in Blender |
| 2026-12-19 to 2026-12-27 | Claude Code (Anthropic), Claude Opus 5.5 and 5.6 | Privacy audit; prepared the public version: licence, citation file, methods page, automatic checks; searched for the published sources; trimming and point-order tools; the settings file and the extra report; the photos of each analysis | Decided what is public, reviewed the files, confirmed the sources, checked the tools in Blender |
| 2026-12-27 | Claude Code (Anthropic), Claude Opus 5.6 | Proposed and wrote the study tables (`--study`), with tests that compare them with the existing batch table and analyses | Approved the plan |
| 2026-12-30 | Claude Code (Anthropic), Claude Opus 5.6 | Proposed and wrote the canine movement methods and the new superimposition choices, the Update Stages button and the warnings of the movement report, with tests against movements calculated by hand; searched for the published sources | Chose what to offer, approved the plan, tried it in Blender and found that new points did not reach the case file |
| 2026-12-30 | Claude Code (Anthropic), Claude Opus 5.6 | Suggested names and searched for existing use of them; renamed Ortho Toolkit to OrthoStudyModel, with a comparison of the results before and after | Chose the name, approved the plan |
| 2026-12-30 | Claude Code (Anthropic), Claude Opus 5.6 | Proposed and wrote the new workflow: one file per analysis, points that count only when placed, superimposition points in the case file, and the comparison of timepoints with its reports and pictures; tests that the results of the existing analyses, the superimposition and the canine methods stayed identical | Found the problems of the old workflow on a real case, decided how the new one works, approved the plan, chose the order of the stages |
| 2027-01-01 | Claude Code (Anthropic), Claude Opus 5.6 | Made the case panel say what the points of each step are for; tests of it | Found the unclear step while trying the plugin, approved the change |
| 2027-01-01 | Claude Code (Anthropic), Claude Opus 5.6 | Canine retraction: pictures with the measured numbers, the tipping seen at right angles to the canine, new colours; took out the Tooth position analysis; tests that the numbers on the pictures are those of the table | Asked for it after a trial on a real case, decided the colours, the views and the points, approved the plan |
| 2027-01-01 | Claude Code (Anthropic), Claude Opus 5.6 | Canine retraction study: two references instead of seven methods, anchorage loss of the first molar, extraction space; searched for the source of the molar rotation; tests against movements calculated by hand; one kind of measurement per picture, three photos per arch for arch perimeter and Lundström | Decided what is measured and between which points, the two references, and which measurements share a picture |

Later changes made with the help of AI get one line each: date, tool and model, what it did, and how
the result was checked.
