# Benchmark source audit v1.1

Reviewed 2026-11-22. These sources inform comparison scope. The current
development cases use recovered CityLearn inputs and project-authored fixture
requests. Third-party artifact reuse requires separate provenance and rights
verification. A paper's license does not establish rights in its datasets.

| Source | Artifact and coverage confirmed from primary source | Overlap and remaining provenance check |
| --- | --- | --- |
| [HomeBench, ACL 2025](https://aclanthology.org/2025.acl-long.597/), [author dataset directory](https://github.com/BITHLP/HomeBench/tree/main/dataset) | Valid and invalid instructions for single and multiple smart-home devices. The author’s dataset directory lists training, validation, test and home-state JSONL files. | English command validity overlaps. No explicit dataset terms located in the inspected repository. Exclude from benchmark inputs. |
| [Preference-to-constraint pilot v1](https://arxiv.org/html/2503.21360v1), [author artifacts](https://github.com/msang/nl-interface/tree/main/nl2optim) | Italian constrained-scheduling utterances. Repository lists base and augmented JSONL, prompts and a scorer. Paper CC BY-NC-SA 4.0. | Direct overlap with request translation. Artifact terms remain unverified and the JSONL body did not load in the audit. Exclude from inputs. |
| [PersonalHomeBench v3](https://arxiv.org/html/2604.16813v3), [author data card](https://huggingface.co/datasets/PHBM-lab/PHBM-dataset) | Personalized household tasks with tool use and multimodal context. | Overlap in personalized tasks and information access. The linked data card returned HTTP 401. Mark as unavailable for artifact inspection and exclude from inputs. |
| [SmartBench v1](https://arxiv.org/html/2603.06636v1), [author repository](https://github.com/horizonsinzqs/SmartBench) | Smart-home anomaly benchmark with device state and transition context. | Direct overlap in anomaly recognition. No explicit artifact license located in the inspected repository. Exclude from inputs. |
| [Trail/Trek v1](https://arxiv.org/abs/2611.00610v1) | Trek-Base, Trek-Robust and Trek-Memory extend HomeBench-style decision evaluation with language variation, home variation and memory. | Direct overlap with typed decisions and language robustness. A pinned downloadable distribution and its terms were not located in the inspected author material. Exclude from inputs. |
| [LBNL FDD, DOE catalog](https://catalog.data.gov/dataset/lbnl-fault-detection-and-diagnostics-datasets), [OEDI record 5763](https://data.openei.org/submissions/5763) | Seven HVAC equipment or system families. OEDI DOI 10.25984/1881324 and DOE metadata identify CC BY 4.0. The linked fan-coil archive documents 15 faults, severity variants and a fault-free case, with separate Brick metadata. | Strong overlap for fault diagnosis and comparison to healthy traces. Commercial HVAC diagnosis comparison. Keep as reference only in this residential development package. |
| [EcoHome Energy Agent](https://github.com/sokistar24/ecohome-energy-agent), [experiment harness](https://github.com/sokistar24/ecohome-experiments) | English multi-appliance scheduling with weather, tariff and software tool use. Public source, sample household data and evaluation harness. | Direct overlap with energy scheduling and architecture. The portfolio README does not establish redistribution rights for sample data. Exclude it from inputs. |
| [El Makroum agentic HEMS](https://github.com/RedaElMakroum/agentic-ai-hems) | Agentic residential scheduling implementation. Repository identifies MIT for code. | Scheduling baseline candidate. MIT applies to repository code. External data rights and baseline fidelity remain separate. No import in this package. |

The distinguishing candidate scope is verified recovery under paired,
physics-constrained residential rollouts with versioned preferences and hidden
mechanism labels. The matrix establishes overlap from inspected sources. It
does not establish global novelty or certify any external dataset for reuse.
P2.10 is complete as a source audit and disposition for the current package: all eight resources are reference-only. No external records, prompts, code or labels are included. A future proposal to import an artifact must pin the exact revision and verify its terms and schema first. The CityLearn-derived package has its own release review under P2.15.
