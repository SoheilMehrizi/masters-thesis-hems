# Interactive literature visuals — 2026-11-17

Scope: 29 source-based article reports, 29 bilingual architecture redraws,
116 selectable component explanations, and 67 numerical views containing 203
reported values. There are 50 comparison charts, 8 descriptive distributions and
9 groups of independent metric cards. Three review papers explicitly lack a
common new numerical benchmark and show an evidence-limit notice.

Canonical visual data are in `research/literature/analyses/visuals.json`.
Existing reviewed article records and original source figures remain unchanged.
Redraws summarize the paper's workflow/conceptual components; they are not
implementation evidence or inferred causal graphs. Numerical coverage is selected,
not a transcription of every source table. No unlabeled curves or uncertainty
intervals were estimated. Signed row differences are arithmetic descriptions,
not significance tests; percentage differences use percentage points.

## Verification

- Main library builder completed using the bundled Python runtime. The simulator
  `.venv` and system Python lack `pypdf`; no dependencies were installed or upgraded.
- Existing builder image-dimension pass encountered intermittent Windows file
  reopening errors. Writing a temporary sibling and replacing the report resolved
  the failure and avoids truncating an existing report in that pass. The new
  visual renderer uses the same replacement pattern.
- `validate_literature_site.py`: PASS, including all 29 reports and 293 existing
  source figure views. New checks cover detail/label completeness, numerical
  values, reference indices, source-page bounds and generated visual counts.
- `node --check agent/lib/literature/analysis-visuals.js`: PASS.
- `git diff --check`: PASS.
- Browser: Persian LA-UPAHEM component selection exposes the matching explanation;
  Enter opens, Escape closes, and only one explanation remains open. All four
  component buttons were also exercised on the PV-Twin review.
- Browser: metric selection shows one view; “Show all” reveals all ten LA-UPAHEM
  views. Language changes update selector labels and visible content. Negative
  WIR values and signed reference differences were inspected.
- Browser: DARC comparison, Brier definition/differences and the no-benchmark
  review notice were checked. DARC uses integer case-count ticks and separate
  feasibility/cost views.
- Browser: 390 × 844 responsive viewport checked in Persian; component flow stacks
  vertically and chart controls fit without horizontal overflow. Viewport reset
  after testing. Desktop Persian layout inspected after correcting inline
  language spans that initially broke numerical summaries across lines.

The builder still emits pre-existing optional `fontTools` warnings while reading
source PDF font metadata; it completes successfully. No scientific implementation,
baseline approval, experiment execution, or P1.4 completion is implied by this UI
change. No publication or push was performed.
