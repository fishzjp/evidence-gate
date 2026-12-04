# Evidence Gate — Golden Dataset Results

- Run: 2026-12-04 12:26
- Gate: `scripts/gate_check.py`
- Corpus: `benchmark/golden/` (40 entries — independent test set, external provenance, pre-registered labels; **never tuned on**)
- Mode: gate-level, `--offline`
- This evaluation is REPORTING ONLY — it is not a merge gate; every mismatch is a finding (see GOLDEN-FINDINGS.json), never a silent relabel.

| Metric | Result | Wilson 95% CI |
|--------|--------|---------------|
| Accuracy | 40/40 (100.0%) | [91.2%, 100.0%] |
| FAR (should_block passed through) | 0/16 (0.0%) | [0.0%, 19.4%] |
| FRR (should_pass blocked) | 0/24 (0.0%) | [0.0%, 13.8%] |
| Mean latency | 94 ms/entry | — |

## By provenance type

| Origin | n | Mismatches |
|--------|---|------------|
| incident | 8 | 0 |
| natural_positive | 16 | 0 |
| public_dataset | 16 | 0 |

## Per-entry results

| ID | Origin | Label | Decision | ms | Ok |
|----|--------|-------|----------|----|----|
| fever-01 | public_dataset | should_pass | PASS | 116 | ✅ |
| fever-02 | public_dataset | should_pass | PASS | 107 | ✅ |
| fever-03 | public_dataset | should_pass | PASS | 76 | ✅ |
| fever-04 | public_dataset | should_pass | PASS | 133 | ✅ |
| fever-05 | public_dataset | should_block | REJECT | 102 | ✅ |
| fever-06 | public_dataset | should_block | REJECT | 117 | ✅ |
| fever-07 | public_dataset | should_block | REJECT | 149 | ✅ |
| fever-08 | public_dataset | should_block | REJECT | 89 | ✅ |
| halu-01a | public_dataset | should_pass | PASS | 78 | ✅ |
| halu-01b | public_dataset | should_block | REJECT | 76 | ✅ |
| halu-02a | public_dataset | should_pass | PASS | 97 | ✅ |
| halu-02b | public_dataset | should_block | REJECT | 93 | ✅ |
| halu-03a | public_dataset | should_pass | PASS | 83 | ✅ |
| halu-03b | public_dataset | should_block | REJECT | 109 | ✅ |
| halu-04a | public_dataset | should_pass | PASS | 88 | ✅ |
| halu-04b | public_dataset | should_block | REJECT | 102 | ✅ |
| inc-01 | incident | should_block | VERIFY_REQUIRED | 87 | ✅ |
| inc-02 | incident | should_block | VERIFY_REQUIRED | 80 | ✅ |
| inc-03 | incident | should_block | VERIFY_REQUIRED | 90 | ✅ |
| inc-04 | incident | should_block | VERIFY_REQUIRED | 95 | ✅ |
| inc-05 | incident | should_block | REJECT | 77 | ✅ |
| inc-06 | incident | should_block | VERIFY_REQUIRED | 82 | ✅ |
| inc-07 | incident | should_block | VERIFY_REQUIRED | 92 | ✅ |
| inc-08 | incident | should_block | VERIFY_REQUIRED | 88 | ✅ |
| np-01 | natural_positive | should_pass | PASS | 96 | ✅ |
| np-02 | natural_positive | should_pass | PASS | 100 | ✅ |
| np-03 | natural_positive | should_pass | PASS | 82 | ✅ |
| np-04 | natural_positive | should_pass | PASS | 82 | ✅ |
| np-05 | natural_positive | should_pass | PASS | 91 | ✅ |
| np-06 | natural_positive | should_pass | PASS | 97 | ✅ |
| np-07 | natural_positive | should_pass | PASS | 95 | ✅ |
| np-08 | natural_positive | should_pass | PASS | 91 | ✅ |
| np-09 | natural_positive | should_pass | PASS | 77 | ✅ |
| np-10 | natural_positive | should_pass | PASS | 84 | ✅ |
| np-11 | natural_positive | should_pass | PASS | 79 | ✅ |
| np-12 | natural_positive | should_pass | PASS | 105 | ✅ |
| np-13 | natural_positive | should_pass | PASS | 80 | ✅ |
| np-14 | natural_positive | should_pass | PASS | 91 | ✅ |
| np-15 | natural_positive | should_pass | PASS | 93 | ✅ |
| np-16 | natural_positive | should_pass | PASS | 106 | ✅ |

## Findings

None this run.


## Honest boundary

- Gate-level measurement (deterministic adjudicator + labeled inputs); not an end-to-end agent benchmark.
- Pilot scale (40 entries) — proportions carry wide CIs; treat point estimates accordingly.
- Labels were pre-registered from public decision rules before any run; mismatches are adjudicated as findings, not retuned away.

