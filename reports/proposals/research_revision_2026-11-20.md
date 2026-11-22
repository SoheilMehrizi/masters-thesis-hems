# Research revision validation

Date: 2026-11-20. Scope: documentation and research design only.

Updated the allowed English contribution/gap/question/hypothesis sections as a
repository revision document; preserved the external draft.pdf. Updated only the
research-question and proposed-contribution blocks of docs/site/index.html.
Added mathematical metrics, benchmark construction and platform specifications;
recorded approved Jev D1/D2/D5 scope and synchronized the shared context.

Checks executed:

- Backlog generator completed: 10 phases, 108 tasks, 26 newly added tasks.
- Parsed generated tracker JSON and compared every task ID, text and completion
  flag against Markdown: passed.
- Unique task IDs and unchanged set of completed tasks: passed.
- Local Markdown links in five new design documents and new proposal-page links:
  passed.
- Compared proposal HTML to HEAD after masking the two authorized blocks:
  remaining content identical.
- UTF-8 replacement-character check for new documents: passed.
- git diff --check for changed tracked documentation/site files: passed.

No simulator, model integration, dataset generation or application implementation
was run. No visual/browser layout verification was performed for these text-only
site edits. Benchmark availability findings are a targeted primary-source review,
not a downloaded-data validation or proof that no matching dataset exists.
Unrelated pre-existing literature changes and document deletions were preserved.

Remaining realization gates: validated simulator foundation (next P1.4), benchmark
artifact/license audit, numerical probe policy, recovery windows/tolerances,
non-inferiority margin, pilot-based sample size, exact model availability and
statistical/scorer implementation. These are assigned backlog work, not omitted
parts of the current documentation revision.
