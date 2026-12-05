# Confirmatory analysis (test windows, protocol_freeze_v1)

Assigned runs 78720, not completed 2, unassessed 0.

| Hypothesis | Estimate | p | Verdict |
|---|---|---|---|
| H1 primary (handover, realistic, reference) | +0.255 (95% CI +0.155 to +0.351; n = 141, 8 windows, 1 house) | one-sided 0.0000 | supported |
| H2a full - rule_diagnosis | +0.255 (95% CI +0.155 to +0.351; n = 141, 8 windows, 1 house) | Holm 0.0000 | supported |
| H2b full - bayesian_diagnosis | +0.035 (95% CI -0.091 to +0.197; n = 141, 8 windows, 1 house) | Holm 0.7758 | not supported |
| H2c full - adaptive_model | +0.298 (95% CI +0.070 to +0.512; n = 141, 8 windows, 1 house) | Holm 0.0172 | supported |
| H3 full - no_twin_ranking | +0.035 (95% CI +0.000 to +0.090; n = 141, 8 windows, 1 house) | Holm 0.2943 | not supported |
| H4 full_active - full (probe-eligible) | +0.000 (95% CI +0.000 to +0.000; n = 141, 8 windows, 1 house) | Holm 1.0000 | not supported |
| H1 onset co-primary | +0.236 (95% CI +0.192 to +0.287; n = 191, 8 windows, 1 house) | one-sided 0.0000 | supported |

## Generalisation (estimation only)

* all_houses_realistic: +0.193 (95% CI +0.100 to +0.272; n = 488, 8 windows, 4 houses)
* all_houses_clean: +0.267 (95% CI +0.229 to +0.306; n = 890, 8 windows, 4 houses)
* reference_clean: +0.307 (95% CI +0.248 to +0.348; n = 218, 8 windows, 1 house)
* onset_all_houses_realistic: +0.178 (95% CI +0.108 to +0.251; n = 691, 8 windows, 4 houses)
* resstock-amy2018-2021-release-1-102040 (realistic handover): +0.255 (95% CI +0.155 to +0.351; n = 141, 8 windows, 1 house)
* resstock-amy2018-2021-release-1-355180 (realistic handover): +0.268 (95% CI +0.214 to +0.304; n = 112, 5 windows, 1 house)
* resstock-amy2018-2021-release-1-43404 (realistic handover): +0.137 (95% CI +0.041 to +0.247; n = 168, 7 windows, 1 house)
* resstock-amy2018-2021-release-1-523457 (realistic handover): +0.075 (95% CI +0.000 to +0.200; n = 67, 3 windows, 1 house)

## Secondary endpoints, full vs diagnosis-free (positive = full better)

* comfort_dh: +3.483 (95% CI +2.471 to +4.599; n = 272, 8 windows, 1 house)
* cost: -0.464 (95% CI -0.650 to -0.300; n = 272, 8 windows, 1 house)
* ev_deadline_met: +0.026 (95% CI +0.000 to +0.070; n = 272, 8 windows, 1 house)

## Verified recovery by method (primary cohort)

* adaptive_model: 0.645
* agentic_fdd_diagnosis: 0.688
* bayesian_diagnosis: 0.908
* dbn_diagnosis: 0.688
* diagnosis_free: 0.688
* eecl_diagnosis: 0.574
* full: 0.943
* full_active: 0.943
* full_causal: 0.915
* full_robust: 0.993
* no_twin_ranking: 0.908
* optimizer_only: 0.688
* oracle_witness: 1.000
* rule_based: 0.156
* rule_diagnosis: 0.688
