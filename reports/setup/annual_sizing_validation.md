# P1.4 — annual equipment sizing verification

Executed 2026-11-21. P1.4 is complete. This is sizing reproduction, not physical
calibration or seasonal thermal-response validation.

## Procedure and provenance

The researcher approved an isolated sizing dependency installation on 2026-11-21.
NREL-PySAM 7.1.1.post1 matches `data/recovered/requirements-lock.txt` and is
installed under `.tools/sizing`; the existing runtime lock is unchanged.
The recovered README mentions `pysam-install.json`, but that file is absent from
the recovered package. Original wheel-hash equivalence is therefore not claimed.

`scripts/simulation/reproduce_sizing.py` verifies recovered payload integrity,
the pinned clean CityLearn checkout and original dataset hashes. It copies
`freeze_sizing.py` and `probe.py` byte-for-byte into a new `outputs/sizing/`
directory, then executes the original sizing procedure there. Recovered files
are checked again afterward. No original source, schema, data or weights change.

The procedure loads the official Alameda schema, takes its first building
(`resstock-amy2018-2021-release-1-102040`) and sizes once over all 8,760 rows,
before rollout. The schema seed is **102040**; **2022** is the separate episode
reset seed. HVAC and DHW use the official demand-based sizing methods. Battery
sizing uses mean daily peak estimated baseline electricity demand and the
sampled equipment model. PV uses annual estimated baseline electricity demand,
EPW weather, sampled panel parameters and PVWatts, constrained by roof area.
The resulting ratings and PV generation series are frozen by the original script.

## Results

[Annual comparison evidence](annual_sizing_reproduction.json): **22/22 PASS**.
All 21 serialized device attributes match exactly, including efficiency and
battery curves. The complete 8,760-row building dataframe matches exactly;
maximum PV profile difference is **0**. Schema root paths and device UUIDs
are not equipment discrepancies and are not compared as ratings.

| Equipment | Reproduced rating |
| --- | --- |
| Cooling | 3.1479172706604004 kW |
| Heating | 7.029416561126709 kW |
| Domestic hot water | 13.984025001525879 kW |
| Battery | 9.899999999999999 kWh; 1.61 kW |
| PV | 10.08 kW |

[Frozen-window evidence](frozen_sizing_checks.json): **9/9 PASS**. Each window
(0–72, 4344–4416 and 8687–8759, inclusive) is initialized/reset three times with
seed 2022, with a 72-transition zero-action rollout between resets. HVAC, DHW,
PV and battery nominal ratings match the recovered reference exactly at each
reset. These checks concern frozen initial equipment ratings; they do not
claim battery capacity cannot change during operation through modeled aging.

## Repeat

From the repository root in PowerShell:

```powershell
$env:UV_CACHE_DIR = Join-Path $PWD '.uv-cache'
.\.tools\bin\uv.exe pip install --python .venv/Scripts/python.exe --target .tools/sizing -r environments/simulation/requirements-sizing.lock
.\.venv\Scripts\python.exe scripts/simulation/reproduce_sizing.py
.\.venv\Scripts\python.exe scripts/simulation/check_frozen_sizing.py
```

Detailed evidence retains source/script hashes, actual comparisons and output
location. Generated data stays in ignored `outputs/`. The frozen scenario is
not a calibrated Digital Twin. EV/tariff validity, action/observation contracts
and full seasonal reference experiments remain P1.5–P1.9 work.
