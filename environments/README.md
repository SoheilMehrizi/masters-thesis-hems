# Environment definitions

This folder contains dependency specifications, not installed Python environments.

| Definition | Purpose |
| --- | --- |
| `simulation/requirements.lock` | Pinned Python 3.11.9 simulator dependencies |
| `simulation/requirements-ui.in` | Optional dashboard dependency inputs |
| `simulation/requirements-ui.lock` | Pinned optional UI dependencies in the simulator environment |
| `notebook/requirements.lock` | Full lock of the Phase 5-7 notebook kernel |
| `notebook/requirements-results.txt` | Pinned direct dependencies of the final results notebook (Python 3.14.2) |
| `agent-tools/requirements.txt` | Existing literature-tool Python dependencies |

The active simulator environment remains at `.venv/`. Local runtimes and caches
remain at `.python/`, `.tools/`, `.uv-cache/` and `.build-tmp/`; none were moved,
recreated or upgraded during restructuring. Do not copy installed environments
between paths. Recreate them only as a separate, verified task when needed.

Document authoring uses the bundled Codex workspace dependencies, including
python-docx and render helpers. Resolve their runtime through the dependency
loader; the literature requirements file is not a complete document runtime lock.
Credentials belong in local ignored configuration, never in these definitions.

Canonical setup command from the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup/setup.ps1
```
