# Project structure

The repository was reorganized on 2026-11-17 following researcher approval.
P0 design is complete; P1.4 remains the next research implementation task.
Directory organization does not establish implementation of later phases.

| Location | Responsibility |
| --- | --- |
| `src/hems_sim/simulation/` | CityLearn adapters and recovered environment loading |
| `src/hems_sim/experiments/` | Experiment execution and persistence |
| `src/hems_sim/validation/` | Simulator and artifact verification |
| `src/hems_sim/ui/` | Dashboard implementation |
| `scripts/setup/`, `scripts/simulation/`, `scripts/ui/` | Thin public commands |
| `configs/simulation/` | Active audited simulator configuration |
| `configs/examples/` | Portable examples added as components are implemented |
| `environments/` | Dependency specifications; installed runtimes remain local |
| `agent/agent.md` | Coding-assistant context and contributor instructions |
| `agent/scripts/` | Categorized literature, document, backlog and preview commands |
| `agent/lib/` | Shared tooling paths, server and literature renderer helpers |
| `research/literature/` | Canonical inventory, reviewed analysis JSON, source text and manifests |
| `docs/research/` | Agreed P0 specifications |
| `docs/planning/` | Canonical Markdown backlog |
| `docs/proposals/` | Retained DOCX deliverables and diagram assets |
| `docs/site/` | Generated local website and published metadata snapshots |
| `reports/setup/`, `reports/literature/`, `reports/proposals/` | Retained evidence and validation records |
| `reports/structure/` | Relocation manifest and restructuring checks |
| `outputs/` | Ignored runs, document previews, literature preview sheets and temporary builds |
| `tests/simulation/`, `tests/ui/`, `tests/tooling/` | Categorized regression checks |

Paths in this table are relative to the repository root. Data archives in
`exports/`, recovered artifacts in `data/recovered/`, vendor sources in `vendor/`
and installed runtimes were preserved. Reviewed literature records were relocated
without rerunning their authoring generators. Published inventory/figure manifests
are snapshots; canonical copies are under `research/literature/`.

## Compatibility

The former `hems_sim.environment` import and the `hems_sim.experiments` and
`hems_sim.validation` interfaces remain available. Former public script paths are
thin launchers for categorized commands. Use canonical locations for new work.

Start the preview with `agent/scripts/preview/serve_literature.ps1`. The server
maps old project/backlog/literature URLs to `/site/`, and serves retained reports
explicitly. Static redirect pages also preserve bookmarked HTML URLs when using
a basic server rooted at `docs/`. Redirects retain query strings and fragments.
Backlog browser storage uses the same key and origin; relocation does not reset
saved progress. Use the same preview port to retain that origin.

## Migration evidence

`reports/structure/migration_manifest.json` records 103 relocation operations and
hashes of 1,142 files. All checked files retained identical bytes at relocation.
Subsequent edits update path references, navigation and launchers. Binary proposal
files, reviewed analysis JSON, recovered source artifacts and installed runtimes
are not regenerated as part of this change. Follow-up check results are recorded
separately in `reports/structure/validation.json`.
