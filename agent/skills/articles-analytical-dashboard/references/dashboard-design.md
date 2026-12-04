# Preserve the original Technical Dashboard

Bundled CSS and reading scripts were taken from the user's reviewed literature dashboard in `masters-thesis-hems/docs/site/literature` on 2026-12-02. They are reusable presentation assets, not research content. No original article records, thesis decisions or absolute source paths are bundled.

Load `style.css`, `design.css`, `theme.css`, `figures.css`, then `analysis-visuals.css`. The later navy theme intentionally overrides the earlier base style. Keep navy panels, cyan/teal accents, compact metadata/cards, responsive layout and a sticky report contents list. Use the existing class conventions instead of redesigning the dashboard.

Keep English, Persian and Both options; one language is visible initially. Persian prose must have `lang="fa" dir="rtl"`. Language preference must be project-scoped. The scripts supplied with the baseline retain reading progress, contents highlighting, source expansion, image enlargement, zoom and previous/next navigation.

Landing page: project name/topic, accurate corpus counts and coverage status, category filter, title/DOI search, article cards with source preview, and research-map navigation. Keep partial articles visibly partial.

Article pages: identity and coverage, all important analysis sections, clickable cited evidence pages, original figures/tables, bibliography, project-role assessment, source PDF, and interactive visual explanations.

Add a source-grounded architecture/conceptual redraw for each paper where meaningful. Components should expose bilingual explanations via keyboard-accessible buttons; details should remain readable without JavaScript. Explain that a reviewer redraw is not a reproduced implementation or causal graph.

Add numerical comparisons from reviewed printed values when available. Show units, scale/ticks, context, improvement direction, reference and signed row-minus-reference differences; use metric cards for independent endpoints. Missing comparable data requires an explicit evidence-limit notice. Keep charts inspectable and printable, with a comparison selector when useful.

`render_analysis_visuals.py` in this references directory is the original renderer, supplied as implementation reference. It expects the old repository paths and record structure: adapt its data paths/IDs and validate inputs before reuse. It is not a standalone command. Read it when adding architecture diagrams/charts. The matching CSS/JS are already bundled. Do not copy its old hard-coded article exceptions into new project logic.

Keep the final artifact offline and portable: local relative links/assets, no runtime CDN or fetch requirement for displaying reviewed content. Preserve search and all reports when unzipped elsewhere. Avoid empty figure navigators, dead controls and false claims of visual/browser verification.
