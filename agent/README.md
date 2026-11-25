# Agent workspace

Start with [agent.md](agent.md) for research scope, current decisions, scientific
boundaries and handoff. Root AGENTS.md remains the discovery entry point.
This directory contains development assistance; research runtime agents belong
in the application package when implemented.

| Handoff document | Use it for |
| --- | --- |
| [User manual](USER_MANUAL.md) | Start the dashboard, run and compare simulations, reproduce research checks and read the results |
| [Project handoff](PROJECT_HANDOFF.md) | Research design, code map, verified results, environment and current blockers |
| [Completed tasks](COMPLETED_TASKS.md) | All 48 completed tasks with scoped status and evidence links |
| [Remaining tasks](REMAINING_TASKS.md) | All 60 open tasks with deliverables and required validation. Start at P5.6. |

## Categorized tooling

Paths below are relative to agent/.

| Location | Responsibility |
| --- | --- |
| scripts/literature/ | Library build, source preparation, figure views and checks |
| scripts/literature/authoring/ | Historical record generators; deliberate use only |
| scripts/documents/ | Persian proposals, diagram sources and Word rendering |
| scripts/backlog/ | Generate the tracker from canonical Markdown |
| scripts/preview/ | Loopback documentation preview launcher |
| lib/project_paths.py | Shared tooling paths and metadata publication |
| lib/literature/ | Render helpers invoked by the main library builder |
| lib/preview_server.py | Canonical routes, legacy redirects and retained reports |

Reviewed records in research/literature/analyses/ are authoritative. Historical
author_*.py and review_group_data.py can overwrite manual corrections. Do not
run them as a batch or as a prerequisite to rebuilding the site. Renderer files
under lib/literature/ require the main builder's namespace.

## Commands

Run from the repository root. Literature dependencies are defined in
environments/agent-tools/requirements.txt. The simulator .venv retains its pinned
runtime. Document authoring uses bundled Codex workspace dependencies resolved
through the dependency loader. No installed environments were moved or upgraded.

~~~powershell
python agent/scripts/literature/build_literature_site.py
python agent/scripts/literature/validate_literature_site.py
python agent/scripts/backlog/build_backlog_page.py

# Only when source evidence or checked figure views change
python agent/scripts/literature/prepare_literature_assets.py
python agent/scripts/literature/prepare_figure_views.py article-24 article-25

powershell -ExecutionPolicy Bypass -File agent/scripts/preview/serve_literature.ps1
~~~

Project preview: http://127.0.0.1:8768/site/index.html
Library: http://127.0.0.1:8768/site/literature/index.html
Old URLs redirect. Reuse port 8768 to preserve browser-storage origin; notes and
checks remain browser-local and exportable.

## Sources and outputs

- Canonical inventory: research/literature/inventory.json
- Reviewed records: research/literature/analyses/
- Retained source text: research/literature/extracted_text/
- Canonical figure/provenance manifests: research/literature/manifests/
- Published pages and metadata snapshots: docs/site/literature/
- P0 specifications: docs/research/
- Backlog source: docs/planning/PROJECT_BACKLOG.md
- Retained validation: reports/setup/, reports/literature/, reports/proposals/
- Regenerable previews and temporary runs: ignored outputs/

The original PDF directory remains external, recorded in the inventory and
configured in the literature builder. Poppler is required for rendering new
source pages; bundled Node.js/Sharp is used for diagram rasterization.

## Persian proposal workflow

scripts/documents/build_research_proposal.py builds the three-page version;
scripts/documents/build_research_proposal_expanded.py builds the seven-page
version and reuses its checked reference list. The diagram builder
scripts/documents/build_proposal_diagrams.py writes SVG sources into
docs/proposals/assets/. Rasterize them with bundled Sharp before document builds.

On this Windows host, scripts/documents/render_proposal_word.py uses packaged
render_docx.py with native Word export through export_docx_word.ps1 because
LibreOffice is absent. It opens a temporary copy. Word automation may require
execution outside the sandbox. Put previews under
outputs/document_previews/proposals/ and inspect every page before delivery.
Retain final verification records under reports/proposals/; old render evidence
does not verify a changed document.

Former public command paths are thin compatibility launchers. Use categorized
paths for new instructions. See [the structure guide](../docs/PROJECT_STRUCTURE.md)
and reports/structure/ for migration evidence and checks.
