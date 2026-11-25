# P2 local development benchmark package

`evaluator-package.zip` contains the replay scripts, scorer, configuration,
data card, provenance audit and development evidence. Its manifest records a
SHA-256 digest for every other member. Keep the archive in evaluator storage.
`controller-example.json` is a separate public-schema example for local
integration. It carries neither the evaluator record nor settled outcome traces.

Use a prepared project checkout with the pinned CityLearn source, Python 3.11,
the locked runtime and recovered local inputs. The archive preserves repo-relative
paths. It is an overlay for that workspace. The project setup guide explains
the separate simulator data and environment requirements.
The included setup audit, dataset manifest and model audit record the pinned
source, original archive digest, recovered file hashes and model provenance.

```powershell
.\.venv\Scripts\python.exe scripts/simulation/replay_benchmark_development.py
.\.venv\Scripts\python.exe scripts/simulation/package_development_benchmark.py
```

The first command replays the development fixtures and regenerates evidence.
The second verifies the evidence hashes and creates the archive and public
example under `outputs/benchmark/p2-development-v1/`. The same snapshot produces
the same zip bytes. Fresh replay reports carry new timestamps. Compare the
timestamp-free outcome digest for replay equivalence.

The repository MIT license accompanies project code and documentation.
Recovered CityLearn artifacts, model weights and third-party datasets are
omitted. The source audit documents external comparison resources and their
rights limits. Evaluator traces are simulator-derived and retained for local
research. A public distribution requires separate provenance and rights review.

The development baseline evidence consists of matched no-correction controls
and simulator-replayed witnesses. The scorer accepts two distinct action
sequences that restore comfort and meet the same EV deadline. It rejects missed
deadlines, incomplete verification windows, unsafe or unauthorized actions,
changed contracts, failed restoration and failed prevention.
The final controller baselines, full experimental scorer validation and held-out
eligibility remain later evaluation work.
